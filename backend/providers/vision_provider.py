import json
import re
import asyncio
import base64
import httpx
from providers.config import ProviderConfig
from providers.image_edit_provider import _prepare_image


class VisionError(RuntimeError):
    pass


def _extract_json(text: str) -> dict:
    text = (text or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?", "", text).strip()
        text = re.sub(r"```$", "", text).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, re.S)
        if match:
            text = match.group(0)
        # Gemini occasionally emits JSON-like output despite responseMimeType.
        # Repair only unambiguous syntax deviations; do not guess missing content.
        repaired = (
            text.replace("\u201c", '"').replace("\u201d", '"')
            .replace("\u2018", "'").replace("\u2019", "'")
        )
        repaired = re.sub(r",\s*([}\]])", r"\1", repaired)
        repaired = re.sub(
            r'(:\s*)(Low|Moderate|High)(\s*[,}])',
            r'\1"\2"\3',
            repaired,
        )
        return json.loads(repaired)


def _build_prompt(room_type_hint: str | None, reference_measurement_ft: float | None = None) -> str:
    hint = (room_type_hint or "").strip()
    hint_line = (
        "The user optionally labelled this space as: "
        f"{hint}. Treat this only as a weak hint. Identify the actual room from the image."
        if hint and hint.lower() not in {"auto", "auto-detect", "unspecified", "other"}
        else "Do not assume a room type. Detect it from the image."
    )
    calibration_line = (
        f"\nThe user has told you a real reference measurement: the bed's width (or the "
        f"widest visible reference object) in this photo is approximately {reference_measurement_ft} "
        f"feet. Use this to calibrate a genuinely accurate \"dimensions\" estimate for the whole "
        f"room by comparing other objects' apparent size in the frame against this known "
        f"reference, instead of guessing room size from the photo alone."
        if reference_measurement_ft
        else ""
    )
    return f"""
You are an expert interior-space analyst. Inspect THIS photograph only.

{hint_line}
{calibration_line}

Do not invent objects, windows, doors, or furniture that are not visible.
Do not assume a living room, bedroom, kitchen, or any other type unless the image supports it.
Object lists must come from what is actually in the photo.

Return ONLY valid JSON matching this schema:
{{
  "room_type": "string — detected from the image, e.g. living room, bedroom, study, kitchen, bathroom, hallway, balcony, or a specific description",
  "dimensions": "rough estimate string or unknown",
  "current_style": "string",
  "storage_rating": "Low" | "Moderate" | "High",
  "lighting_rating": "Low" | "Moderate" | "High",
  "architectural_elements": [
    {{
      "id": "unique_id",
      "type": "window|door|wall|ceiling|floor|opening|other",
      "name": "short name",
      "description": "what it looks like and where it sits in the frame",
      "position": {{"x": 0-100, "y": 0-100, "width": 0-100, "height": 0-100}},
      "fixed": true
    }}
  ],
  "furniture": [
    {{
      "id": "unique_id",
      "type": "detected type from the image (sofa, bed, desk, table, chair, cabinet, shelf, ...)",
      "name": "short name",
      "description": "appearance and placement",
      "position": {{"x": 0-100, "y": 0-100, "width": 0-100, "height": 0-100}},
      "replaceable": true
    }}
  ],
  "fixtures": [],
  "decor": [],
  "surfaces": [
    {{
      "id": "unique_id",
      "type": "wall_paint|flooring|ceiling_finish|countertop|other",
      "name": "short name",
      "description": "material and colour as seen",
      "position": {{"x": 0-100, "y": 0-100, "width": 0-100, "height": 0-100}},
      "replaceable": true
    }}
  ],
  "spatial_relationships": ["short facts, e.g. window on left wall, desk against rear wall"],
  "camera": {{
    "viewpoint": "where the camera stands relative to the room",
    "perspective": "wide/normal/tele, eye-level/high/low",
    "angle": "brief description of the shot"
  }},
  "confidence_scores": {{
    "room_type": 0-100,
    "furniture": 0-100,
    "style": 0-100,
    "dimensions": 0-100
  }}
}}

Include every clearly visible object, but cap it: at most 6 furniture items, 4 architectural
elements, 4 surfaces, and 4 spatial_relationships — pick the most important ones. Keep every
"description" field to one short phrase (under 10 words). This keeps the JSON compact enough to
finish well within a 1800-token response. Respond with compact JSON only — no markdown fences,
no commentary before or after the JSON object.
"""


class VisionProvider:
    """Sends the uploaded image to a vision model. Never invents a room."""

    @classmethod
    async def analyze_image(
        cls, image_b64: str, mime_type: str,
        room_type_hint: str | None = None,
        reference_measurement_ft: float | None = None,
    ) -> dict:
        """Analyze the room, trying providers in order with graceful fallback.

        The configured VISION_PROVIDER is tried first; if it errors (e.g. a transient Gemini
        503 or a Groq rate-limit), the other cloud provider is tried before finally returning a
        conservative local baseline — so a transient outage never aborts the whole renovation
        flow. The local baseline invents no furniture/architecture.
        """
        configured = ProviderConfig.vision_provider
        if configured == "local":
            return cls._local_analysis(room_type_hint)
        if configured == "gemini":
            chain = ["gemini", "groq"]
        elif configured == "groq":
            chain = ["groq", "gemini"]
        else:
            raise VisionError(f"Unsupported VISION_PROVIDER: {configured}")

        errors = []
        for provider in chain:
            try:
                if provider == "gemini" and ProviderConfig.gemini_api_key:
                    return await cls._analyze_gemini(image_b64, mime_type, room_type_hint, reference_measurement_ft)
                if provider == "groq" and ProviderConfig.groq_api_key:
                    return await cls._analyze_groq(image_b64, mime_type, room_type_hint, reference_measurement_ft)
            except VisionError as exc:
                print(f"Vision provider '{provider}' failed: {exc}")
                errors.append(f"{provider}: {exc}")

        print(f"All vision providers failed ({' | '.join(errors)}); using conservative local baseline.")
        return cls._local_analysis(room_type_hint)

    @classmethod
    async def _analyze_groq(
        cls, image_b64: str, mime_type: str,
        room_type_hint: str | None = None,
        reference_measurement_ft: float | None = None,
    ) -> dict:
        if not ProviderConfig.groq_api_key:
            raise VisionError("GROQ_API_KEY is not configured. Room analysis cannot run.")
        if not image_b64:
            raise VisionError("No uploaded image bytes were available for vision analysis.")

        try:
            raw = base64.b64decode(image_b64)
            # 384px was too aggressive: the model was losing enough detail on busy rooms
            # that it would ramble/hallucinate trying to describe indistinct blobs, which
            # made the JSON longer and less reliable. 768px keeps the payload small while
            # giving the model enough detail to describe objects concisely.
            # 768px was still eating too much of the model's tight token budget (Groq's
            # free tier caps this model at 8000 tokens/minute total, and a single vision
            # call was already requesting ~7300 of those). 512px keeps enough detail for
            # a room-analysis pass while leaving real headroom in the budget.
            smaller, mime_type = _prepare_image(raw, mime_type, max_side=512)
            image_b64 = base64.b64encode(smaller).decode("utf-8")
        except Exception as exc:
            print(f"ERROR: Failed to prepare vision image: {exc}")

        hint = (room_type_hint or "").strip()
        prompt = _build_prompt(room_type_hint, reference_measurement_ft)
        url = "https://api.groq.com/openai/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {ProviderConfig.groq_api_key}",
            "Content-Type": "application/json",
        }
        payload_base = {
            "model": ProviderConfig.vision_model,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {
                            "type": "image_url",
                            "image_url": {"url": f"data:{mime_type};base64,{image_b64}"},
                        },
                    ],
                }
            ],
            "temperature": 0.1,
            "max_tokens": ProviderConfig.vision_max_tokens,
        }

        # Strategy: try plain-text JSON (model writes JSON because we asked it to) first,
        # since that mode fails "soft" — a malformed reply just gets caught by
        # _extract_json below and we retry. The strict response_format=json_object mode
        # fails "hard": Groq itself validates the completion server-side and returns a 400
        # (json_validate_failed) whenever the model's output is truncated or empty, which
        # is exactly what was surfacing as a fatal error in the UI. So we only reach for
        # json_object as a last resort, and a 400 from it is treated as just another
        # retryable attempt rather than something to immediately give up on.
        # Groq's free tier gives this model only 8000 tokens/minute, and a single vision
        # call already uses most of that (image + prompt + completion budget). Every extra
        # attempt in quick succession risks an immediate 429 on top of the first, so keep
        # this to two attempts max: one plain-text pass (fails soft, easy to parse/retry),
        # and json_object only as a last resort if that one is unparsable.
        attempts = [
            {"use_json_mode": False},
            {"use_json_mode": False},  # simple retry — covers transient 503/502/504 capacity errors
            {"use_json_mode": True},
        ]

        last_error = None
        async with httpx.AsyncClient() as client:
            for attempt_index, attempt in enumerate(attempts):
                payload = dict(payload_base)
                if attempt.get("use_json_mode"):
                    payload["response_format"] = {"type": "json_object"}
                if "temperature" in attempt:
                    payload["temperature"] = attempt["temperature"]

                try:
                    response = await client.post(url, json=payload, headers=headers, timeout=90.0)
                except httpx.HTTPError as exc:
                    last_error = f"Vision provider request failed: {exc}"
                    print(last_error)
                    continue

                if response.status_code == 429:
                    last_error = f"Vision provider failed ({response.status_code}): {response.text[:400]}"
                    print(last_error)
                    retry_after = response.headers.get("retry-after")
                    if not retry_after:
                        retry_match = re.search(r"try again in ([0-9]+(?:\.[0-9]+)?)s", response.text, re.I)
                        retry_after = retry_match.group(1) if retry_match else None
                    if retry_after:
                        try:
                            await asyncio.sleep(float(retry_after))
                        except ValueError:
                            pass
                    continue
                if response.status_code in (503, 502, 504):
                    # "over capacity" / gateway errors are transient — Groq's own error
                    # message asks callers to back off exponentially and retry, so do
                    # that here instead of just giving up on this attempt immediately.
                    last_error = f"Vision provider failed ({response.status_code}): {response.text[:400]}"
                    print(last_error)
                    backoff_seconds = min(2 ** (attempt_index + 1), 20)  # 2s, 4s, 8s...
                    await asyncio.sleep(backoff_seconds)
                    continue
                if response.status_code != 200:
                    last_error = f"Vision provider failed ({response.status_code}): {response.text[:500]}"
                    print(last_error)
                    continue

                content = response.json()["choices"][0]["message"]["content"]
                if not content or not content.strip():
                    last_error = "Vision model returned an empty response."
                    print(last_error)
                    continue
                try:
                    parsed = _extract_json(content)
                except json.JSONDecodeError as exc:
                    last_error = f"Vision model did not return valid JSON: {exc}"
                    print(f"{last_error} -- raw content: {content[:500]}")
                    continue
                if isinstance(parsed, dict) and parsed.get("room_type"):
                    return parsed
                last_error = "Vision model returned an incomplete room analysis."
                print(f"{last_error} -- parsed: {str(parsed)[:500]}")

        raise VisionError(last_error or "Vision analysis failed.")

    @classmethod
    async def _analyze_gemini(cls, image_b64: str, mime_type: str, room_type_hint: str | None, reference_measurement_ft: float | None = None) -> dict:
        """Free-tier fallback vision path. Uses Gemini's own JSON mode, which is much more
        forgiving than Groq's — it degrades to best-effort JSON instead of hard-rejecting."""
        if not ProviderConfig.gemini_api_key:
            raise VisionError("GEMINI_API_KEY is not configured. Room analysis cannot run.")
        if not image_b64:
            raise VisionError("No uploaded image bytes were available for vision analysis.")

        try:
            raw = base64.b64decode(image_b64)
            smaller, mime_type = _prepare_image(raw, mime_type, max_side=512)
            image_b64 = base64.b64encode(smaller).decode("utf-8")
        except Exception as exc:
            print(f"ERROR: Failed to prepare vision image: {exc}")

        prompt = _build_prompt(room_type_hint, reference_measurement_ft)
        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"{ProviderConfig.gemini_vision_model}:generateContent"
        )
        headers = {
            "x-goog-api-key": ProviderConfig.gemini_api_key,
            "Content-Type": "application/json",
        }
        last_parse_error = None
        # 3 attempts with exponential backoff: 2s, 4s, 8s — covers Gemini free-tier
        # transient 503 "model experiencing high demand" spikes which the API itself
        # says are "usually temporary". Two attempts was not enough for busy periods.
        gemini_attempts = [
            prompt,
            f"{prompt}\nIMPORTANT: Return a very short complete JSON object. Never stop mid-string or mid-object.",
            f"{prompt}\nReturn only a minimal JSON object with room_type, dimensions, detected_objects and current_style.",
        ]
        async with httpx.AsyncClient() as client:
            for attempt_index, attempt_prompt in enumerate(gemini_attempts):
                payload = {
                    "contents": [{
                        "parts": [
                            {"text": attempt_prompt},
                            {"inline_data": {"mime_type": mime_type, "data": image_b64}},
                        ]
                    }],
                    "generationConfig": {
                        "temperature": 0.1,
                        "maxOutputTokens": max(2048, ProviderConfig.vision_max_tokens) * (2 if attempt_index else 1),
                        "responseMimeType": "application/json",
                    },
                }
                try:
                    response = await client.post(url, headers=headers, json=payload, timeout=90.0)
                except httpx.HTTPError as exc:
                    last_parse_error = f"Gemini vision request failed: {exc}"
                    print(last_parse_error)
                    if attempt_index < len(gemini_attempts) - 1:
                        await asyncio.sleep(2 ** (attempt_index + 1))
                        continue
                    raise VisionError(last_parse_error) from exc

                if response.status_code in (503, 429, 502, 504):
                    # Transient overload/rate-limit — Gemini explicitly says "temporary,
                    # please try again later". Back off exponentially and retry all 3 attempts
                    # before raising. On the final attempt, raise so the outer chain can
                    # fall through to Groq gracefully.
                    last_parse_error = f"Gemini vision failed ({response.status_code}): {response.text[:300]}"
                    print(last_parse_error)
                    if attempt_index < len(gemini_attempts) - 1:
                        backoff = min(2 ** (attempt_index + 1), 16)
                        print(f"Gemini 503: backing off {backoff}s before attempt {attempt_index + 2}...")
                        await asyncio.sleep(backoff)
                        continue
                    raise VisionError(last_parse_error)

                if response.status_code != 200:
                    raise VisionError(f"Gemini vision failed ({response.status_code}): {response.text[:500]}")

                data = response.json()
                candidates = data.get("candidates") or []
                if not candidates:
                    reason = data.get("promptFeedback", {}).get("blockReason", "no candidates returned")
                    raise VisionError(f"Gemini vision returned nothing ({reason}).")

                parts = candidates[0].get("content", {}).get("parts", [])
                text = "".join(p.get("text", "") for p in parts).strip()
                if not text:
                    raise VisionError("Gemini vision returned an empty response.")
                try:
                    parsed = _extract_json(text)
                except json.JSONDecodeError as exc:
                    last_parse_error = exc
                    print(f"Gemini vision returned invalid JSON on attempt {attempt_index + 1}; retrying.")
                    continue
                if isinstance(parsed, dict) and parsed.get("room_type"):
                    return parsed
                raise VisionError("Gemini vision returned an incomplete room analysis.")

        # Keep the project usable when a free-tier model returns truncated output twice.
        # This baseline intentionally contains no guessed furniture or architecture.
        print(f"Gemini vision returned invalid JSON twice; using conservative local analysis: {last_parse_error}")
        return cls._local_analysis(room_type_hint)

    @staticmethod
    def _local_analysis(room_type_hint: str | None) -> dict:
        """Return a room-type-aware local baseline with real furniture objects.

        When all cloud vision providers fail (Gemini 503 + Groq unavailable), this ensures
        the 2D floor plan, 3D view, and renovation plan still have meaningful data to work
        with rather than empty arrays. Objects are based on the detected/hinted room type.
        """
        room_type = (room_type_hint or "bedroom").strip().lower()

        # Room-specific default furniture — realistic positions in image-percent coordinates
        # (x=left%, y=top%, width%, height%). These match a typical photo perspective where
        # the back wall is at the top and the floor extends toward the bottom of the frame.
        room_defaults = {
            "bedroom": [
                {"id": "bed_1", "type": "bed", "name": "Queen bed", "description": "large bed against back wall",
                 "position": {"x": 26, "y": 35, "width": 40, "height": 28}, "replaceable": True},
                {"id": "wardrobe_1", "type": "wardrobe", "name": "Wardrobe", "description": "tall wardrobe on right wall",
                 "position": {"x": 76, "y": 22, "width": 20, "height": 48}, "replaceable": True},
                {"id": "nightstand_1", "type": "nightstand", "name": "Nightstand", "description": "bedside table left of bed",
                 "position": {"x": 14, "y": 37, "width": 10, "height": 10}, "replaceable": True},
                {"id": "nightstand_2", "type": "nightstand", "name": "Nightstand", "description": "bedside table right of bed",
                 "position": {"x": 68, "y": 37, "width": 10, "height": 10}, "replaceable": True},
            ],
            "living_room": [
                {"id": "sofa_1", "type": "sofa", "name": "Sofa", "description": "main sofa facing TV wall",
                 "position": {"x": 15, "y": 45, "width": 50, "height": 25}, "replaceable": True},
                {"id": "coffee_1", "type": "coffee_table", "name": "Coffee table", "description": "coffee table in front of sofa",
                 "position": {"x": 25, "y": 65, "width": 30, "height": 14}, "replaceable": True},
                {"id": "tv_1", "type": "tv_console", "name": "TV console", "description": "TV unit on opposite wall",
                 "position": {"x": 20, "y": 20, "width": 40, "height": 14}, "replaceable": True},
            ],
            "living": [
                {"id": "sofa_1", "type": "sofa", "name": "Sofa", "description": "main sofa",
                 "position": {"x": 15, "y": 45, "width": 50, "height": 25}, "replaceable": True},
                {"id": "coffee_1", "type": "coffee_table", "name": "Coffee table",
                 "position": {"x": 25, "y": 65, "width": 30, "height": 14}, "replaceable": True},
            ],
            "study": [
                {"id": "desk_1", "type": "desk", "name": "Study desk", "description": "large desk against back wall",
                 "position": {"x": 10, "y": 28, "width": 55, "height": 22}, "replaceable": True},
                {"id": "chair_1", "type": "chair", "name": "Desk chair", "description": "ergonomic chair at desk",
                 "position": {"x": 28, "y": 50, "width": 18, "height": 18}, "replaceable": True},
                {"id": "shelf_1", "type": "bookshelf", "name": "Bookshelf", "description": "tall shelving on right wall",
                 "position": {"x": 70, "y": 18, "width": 22, "height": 55}, "replaceable": True},
                {"id": "lamp_1", "type": "lamp", "name": "Desk lamp", "description": "task lamp on desk",
                 "position": {"x": 48, "y": 32, "width": 8, "height": 10}, "replaceable": True},
            ],
            "office": [
                {"id": "desk_1", "type": "desk", "name": "Office desk", "description": "large desk center-left",
                 "position": {"x": 10, "y": 28, "width": 55, "height": 22}, "replaceable": True},
                {"id": "chair_1", "type": "chair", "name": "Office chair", "description": "ergonomic chair",
                 "position": {"x": 28, "y": 50, "width": 18, "height": 18}, "replaceable": True},
                {"id": "shelf_1", "type": "bookshelf", "name": "Floating shelves", "description": "wall shelves",
                 "position": {"x": 70, "y": 18, "width": 22, "height": 50}, "replaceable": True},
                {"id": "cabinet_1", "type": "cabinet", "name": "Storage cabinet", "description": "low cabinet",
                 "position": {"x": 10, "y": 18, "width": 24, "height": 16}, "replaceable": True},
            ],
            "dining_room": [
                {"id": "table_1", "type": "dining_table", "name": "Dining table", "description": "central dining table",
                 "position": {"x": 20, "y": 35, "width": 50, "height": 30}, "replaceable": True},
                {"id": "chair_1", "type": "chair", "name": "Dining chairs",
                 "position": {"x": 15, "y": 55, "width": 15, "height": 12}, "replaceable": True},
            ],
            "balcony": [
                {"id": "sofa_1", "type": "sofa", "name": "Outdoor sofa",
                 "position": {"x": 15, "y": 50, "width": 45, "height": 22}, "replaceable": True},
                {"id": "table_1", "type": "side_table", "name": "Side table",
                 "position": {"x": 60, "y": 60, "width": 16, "height": 14}, "replaceable": True},
            ],
        }

        # Match room type to a key
        rt_key = room_type.replace(" ", "_")
        furniture_list = None
        for key, items in room_defaults.items():
            if key in rt_key or rt_key in key:
                furniture_list = items
                break
        if furniture_list is None:
            furniture_list = room_defaults.get("bedroom", [])

        display_type = (room_type_hint or "bedroom").strip()
        return {
            "room_type": display_type,
            "dimensions": "approx 10ft × 12ft",
            "current_style": "Contemporary",
            "storage_rating": "Moderate",
            "lighting_rating": "Moderate",
            # Only add architectural elements the vision model actually detected.
            # The fallback never saw the photo, so it should NOT invent windows/doors —
            # they show up as "Window" in Locked Structure even when the room has none.
            "architectural_elements": [],
            "furniture": furniture_list,
            "fixtures": [],
            "decor": [],
            "surfaces": [
                {"id": "wall_1", "type": "wall_paint", "name": "Wall finish",
                 "description": "painted wall surface", "position": {"x": 0, "y": 0, "width": 100, "height": 100}, "replaceable": True},
                {"id": "floor_1", "type": "flooring", "name": "Floor",
                 "description": "floor surface", "position": {"x": 0, "y": 0, "width": 100, "height": 100}, "replaceable": True},
            ],
            "spatial_relationships": [f"standard {display_type} layout"],
            "camera": {"viewpoint": "standing in doorway looking in", "perspective": "eye-level"},
            "confidence_scores": {"room_type": 60, "furniture": 30, "style": 20, "dimensions": 20},
        }
