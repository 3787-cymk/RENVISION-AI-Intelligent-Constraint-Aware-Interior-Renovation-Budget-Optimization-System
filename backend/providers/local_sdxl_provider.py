import asyncio
import base64
import hashlib
import io
import json
import re
import threading

from providers.config import ProviderConfig

try:
    from PIL import Image
except ImportError:  # pragma: no cover
    Image = None


class LocalSDXLError(RuntimeError):
    pass


def _extract_plan_items(instruction: str) -> list[dict]:
    marker = "RENOVATION PLAN TO APPLY"
    idx = instruction.find(marker)
    if idx == -1:
        return []
    tail = instruction[idx + len(marker):].strip()
    try:
        items, _ = json.JSONDecoder().raw_decode(tail)
        return [it for it in items if isinstance(it, dict)]
    except Exception:
        return []


def _condense_prompt(instruction: str) -> tuple[str, bool]:
    """
    Build a SDXL-Turbo img2img prompt that actually changes the room visually.
    
    SDXL-Turbo at strength 0.72 = ~4 effective steps. The prompt MUST be specific
    enough to override the source photo's appearance. Generic terms like "same walls"
    actively prevent changes. Instead: lead with the exact colour + material changes.

    Token order (most important first — CLIP cuts at ~77 tokens / 350 chars):
      1. USER OVERRIDE  — "white walls", "black rug" — must apply exactly
      2. ADD items      — new furniture to place
      3. Wall colour    — specific paint/finish colour (most visible change)
      4. Key furniture  — main furniture piece + material
      5. Room anchor    — keep same geometry/camera
      6. Lighting
      7. Avoidance
      8. Quality tag
    """
    def _extract(pattern: str, default: str = "") -> str:
        m = re.search(pattern, instruction, flags=re.IGNORECASE)
        return m.group(1).strip() if m else default

    room_type = _extract(r"Detected Room Type:\s*(.+)")
    override_match = re.search(
        r"USER OVERRIDE[^:]*:\s*(.+?)(?:\n\n|\Z|ROOM-SPECIFIC|HARD CONSTRAINTS|COLOR MANDATE)",
        instruction, flags=re.IGNORECASE | re.DOTALL
    )
    design_notes = override_match.group(1).strip().replace("\n", " ") if override_match else ""
    palette = _extract(r"COLOR_PALETTE_MARKER:\s*(.+)")
    avoid = _extract(r"COLOR_AVOID_MARKER:\s*(.+)")
    lighting = _extract(r"LIGHTING_MARKER:\s*(.+)")
    furniture = _extract(r"FURNITURE_MARKER:\s*(.+)")
    style_keywords = _extract(r"Concrete materials/colours/finishes to use:\s*(.+)")
    idea_title = _extract(r"Title:\s*(.+)")

    plan_items = _extract_plan_items(instruction)
    add_names = [
        it.get("name") for it in plan_items
        if str(it.get("category") or "").startswith("add_") and it.get("name")
    ]

    is_sparse = (
        True if "SPARSE_ROOM_FURNISH: yes" in instruction
        else False if "SPARSE_ROOM_FURNISH: no" in instruction
        else bool(plan_items) and not any(it.get("tier") == "kept" for it in plan_items)
    )

    parts: list[str] = []

    # 1. USER OVERRIDES — always first, non-negotiable
    if design_notes:
        note = design_notes.strip().rstrip('.')[:75]
        parts.append(f"CHANGE TO: {note}")

    # 2. ADD items — second (user explicitly asked for these)
    if add_names and "ADD:" not in design_notes.upper():
        parts.append("add " + ", ".join(add_names[:2])[:45])

    # 3. Wall colour — most visually impactful change
    #    Extract the primary/dominant colour from palette as specific wall instruction.
    palette_txt = (palette or "").replace("+", ",").strip(" ,")
    primary_colour = ""
    if palette_txt:
        # Try hex codes first
        hex_codes = re.findall(r'#[0-9A-Fa-f]{6}', palette_txt)
        # Try colour words
        colour_words = re.findall(
            r'\b(white|grey|gray|charcoal|navy|cobalt|blue|sage|green|teal|oak|walnut|'
            r'beige|taupe|black|dark|light|warm|cool|cream|ivory|terracotta|mustard|'
            r'rust|brass|gold|emerald|burgundy|pink|coral|sand|natural)\b',
            palette_txt, re.IGNORECASE
        )
        if colour_words:
            primary_colour = " ".join(colour_words[:2])
        elif hex_codes:
            primary_colour = hex_codes[0]

    if primary_colour and not design_notes:
        parts.append(f"{primary_colour} walls")

    # 4. Key furniture — what makes this concept physically different
    furniture_txt = (furniture or style_keywords or "").strip()
    if furniture_txt:
        # Take first 2 items (comma-separated) — most distinctive furniture
        pieces = [p.strip() for p in furniture_txt.split(",")[:2] if p.strip()]
        if pieces:
            parts.append(", ".join(pieces)[:55])

    # 5. Room anchor — keep architecture AND room type; explicitly exclude wrong room types
    room_exclusions = {
        "study": "no sofa no couch no living room no bedroom no dining table",
        "office": "no sofa no couch no living room no bedroom no dining table",
        "bedroom": "no sofa no desk no office no dining table no kitchen",
        "living_room": "no bed no desk no office no kitchen",
        "living": "no bed no desk no office no kitchen",
        "balcony": "no bed no sofa no large furniture",
        "kitchen": "no bed no sofa no desk",
    }
    rt_key = (room_type or "").lower().replace(" ", "_").replace("/", "_")
    room_excl = ""
    for k, excl in room_exclusions.items():
        if k in rt_key:
            room_excl = excl
            break
    room_anchor = f"{room_type or 'room'} interior, same architecture same camera"
    if room_excl:
        room_anchor += f", {room_excl}"
    parts.append(room_anchor)

    # 6. Lighting
    if lighting:
        parts.append(lighting[:40])

    # 7. Palette remainder (secondary/accent colours)
    if palette_txt and not design_notes:
        remaining = palette_txt.replace(primary_colour, "").strip(" ,+")[:35]
        if remaining:
            parts.append(remaining + " accents")

    # 8. Avoidance
    if avoid:
        parts.append("no " + avoid[:40])

    # 9. Sparse room
    if is_sparse:
        parts.append(f"fully furnished {room_type or 'room'}")

    # 10. Concept title as style anchor
    if idea_title and not design_notes:
        parts.append(idea_title[:30] + " style")

    # 11. Quality
    parts.append("photorealistic interior design photo")

    prompt = ", ".join(p for p in parts if p)
    return prompt[:350], is_sparse


def _avoid_negative(instruction: str) -> str:
    m = re.search(r"COLOR_AVOID_MARKER:\s*(.+)", instruction)
    avoid = m.group(1).strip() if m else "brown wood, beige, generic green plants, same furniture"
    # Add room-type exclusions to the negative prompt
    room_m = re.search(r"Detected Room Type:\s*(.+)", instruction, re.IGNORECASE)
    room = (room_m.group(1).strip().lower() if room_m else "")
    room_negatives = {
        "study": "sofa, couch, sectional, living room, dining table, bed, bedroom",
        "office": "sofa, couch, sectional, living room, dining table, bed",
        "bedroom": "sofa, living room, dining table, office desk",
        "living_room": "bed, office desk, bedroom",
        "living": "bed, office desk, bedroom",
        "balcony": "sofa, bed, large furniture",
    }
    extra = ""
    for k, neg in room_negatives.items():
        if k in room:
            extra = neg
            break
    if extra:
        avoid = f"{avoid}, {extra}"
    return (
        f"{avoid}, different room type, changed architecture, changed camera angle, "
        "new walls, warped geometry, blurry, cartoon, low quality"
    )

def _extract_locked_boxes(instruction: str) -> list[dict]:
    marker = "LOCKED ARCHITECTURE REGIONS"
    idx = instruction.find(marker)
    if idx == -1:
        return []
    tail = instruction[idx:]
    bracket = tail.find("[")
    if bracket == -1:
        return []
    try:
        boxes, _ = json.JSONDecoder().raw_decode(tail[bracket:])
        return [b for b in boxes if isinstance(b, dict)]
    except Exception:
        return []


_MAX_PROTECTED_AREA_FRACTION = 0.18  # skip hard-protecting any single region bigger than this share of the frame


def _build_protection_mask(width: int, height: int, boxes: list[dict]):
    from PIL import ImageDraw, ImageFilter
    frame_area = width * height
    mask = Image.new("L", (width, height), 0)
    draw = ImageDraw.Draw(mask)
    drew_anything = False
    for box in boxes:
        try:
            x = float(box.get("x", 0)) / 100 * width
            y = float(box.get("y", 0)) / 100 * height
            w = float(box.get("w") or box.get("width") or 0) / 100 * width
            h = float(box.get("h") or box.get("height") or 0) / 100 * height
            if w <= 0 or h <= 0:
                continue
            if (w * h) / frame_area > _MAX_PROTECTED_AREA_FRACTION:
                # A region this large (e.g. a full-height sliding glass door) would
                # force a big chunk of the ORIGINAL unedited photo back into the
                # render -- that's the exact "leftover image" artifact, not a fix
                # for it. Skip hard-protecting it and rely on the prompt-level
                # preservation instruction instead for anything this size.
                continue
            draw.rectangle([x, y, x + w, y + h], fill=255)
            drew_anything = True
        except Exception:
            continue
    if not drew_anything:
        return None
    # Much wider feather than before so a protected edge blends in gradually
    # rather than showing as a visible seam/patch.
    feather = max(3, min(width, height) // 60)
    return mask.filter(ImageFilter.GaussianBlur(radius=feather))


class LocalSDXLProvider:
    """Local SDXL img2img renderer tuned for Apple Silicon with limited RAM."""

    _pipeline = None
    _load_lock = threading.Lock()
    # MPS (Apple Silicon) does NOT support concurrent GPU command buffers.
    # Running 7 renders in parallel causes "A command encoder is already encoding
    # to this command buffer" assertion failures. Serialise ALL renders on MPS.
    _render_lock = threading.Lock()

    @classmethod
    async def edit_image(cls, image_bytes: bytes, image_mime: str, instruction: str) -> str:
        if Image is None:
            raise LocalSDXLError("Pillow is required for local SDXL rendering.")
        return await asyncio.to_thread(cls._render, image_bytes, instruction)

    @classmethod
    def _load_pipeline(cls):
        if cls._pipeline is not None:
            return cls._pipeline
        try:
            import torch
            from diffusers import AutoPipelineForImage2Image
        except ImportError as exc:
            raise LocalSDXLError(
                "Local SDXL is not installed. Run `pip install -r requirements.txt` in backend."
            ) from exc

        with cls._load_lock:
            if cls._pipeline is None:
                device = "mps" if torch.backends.mps.is_available() else "cpu"
                dtype = torch.float16 if device == "mps" else torch.float32
                pipeline = AutoPipelineForImage2Image.from_pretrained(
                    ProviderConfig.local_sdxl_model,
                    torch_dtype=dtype,
                    variant="fp16" if device == "mps" else None,
                    use_safetensors=True,
                    local_files_only=ProviderConfig.local_sdxl_local_only,
                )
                # Different local models resolve to different diffusers pipeline classes
                # (SDXL vs plain SD1.x), and not every class implements every memory
                # optimization method. Calling one that doesn't exist used to crash the
                # whole render (e.g. 'StableDiffusionImg2ImgPipeline' object has no
                # attribute 'enable_vae_slicing'). Guard each call instead.
                for optimization in ("enable_attention_slicing", "enable_vae_slicing", "enable_vae_tiling"):
                    method = getattr(pipeline, optimization, None)
                    if callable(method):
                        try:
                            method()
                        except Exception as exc:
                            print(f"Local SDXL: {optimization} unavailable/failed, skipping ({exc})")
                pipeline.to(device)
                cls._pipeline = pipeline
                print(f"Local SDXL loaded on {device}: {ProviderConfig.local_sdxl_model}")
        return cls._pipeline

    @classmethod
    def _render(cls, image_bytes: bytes, instruction: str) -> str:
        # Serialise renders on MPS to prevent concurrent GPU command buffer crashes.
        with cls._render_lock:
            return cls._render_locked(image_bytes, instruction)

    @classmethod
    def _render_locked(cls, image_bytes: bytes, instruction: str) -> str:
        try:
            source = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        except Exception as exc:
            raise LocalSDXLError(f"Could not read the uploaded room image: {exc}") from exc

        prompt, is_sparse = _condense_prompt(instruction)
        is_turbo = "turbo" in ProviderConfig.local_sdxl_model.lower()
        negative_prompt = None if is_turbo else _avoid_negative(instruction)

        max_side = ProviderConfig.local_sdxl_max_side
        steps = ProviderConfig.local_sdxl_steps

        # Decide strength based on what's being asked:
        # - Sparse room (needs furnishing): highest strength
        # - User override present (chat/add change): use the dedicated override strength
        # - Normal concept generation: base strength
        has_user_override = bool(re.search(r"USER OVERRIDE[^:]*:.+", instruction, re.IGNORECASE | re.DOTALL))
        if is_sparse:
            strength = ProviderConfig.local_sdxl_sparse_strength
        elif has_user_override:
            strength = ProviderConfig.local_sdxl_user_override_strength
        else:
            strength = ProviderConfig.local_sdxl_strength

        # Ensure at least 2 effective steps (steps * strength >= 2)
        effective_steps = steps * strength
        if effective_steps < 2:
            adjusted_strength = min(1.0, (2 / steps) + 0.01)
            print(
                f"LocalSDXLProvider: steps={steps} * strength={strength} = {effective_steps:.2f} effective "
                f"steps (need >= 2 for img2img). Bumping strength to {adjusted_strength:.2f}."
            )
            strength = adjusted_strength

        last_error = None

        for attempt, side in enumerate((max_side, max(384, max_side // 2))):
            try:
                width, height = cls._sized(source, side)
                resized = source.resize((width, height), Image.Resampling.LANCZOS)
                pipeline = cls._load_pipeline()

                # Seed: derived from the FULL prompt (including user overrides), so
                # "make wall white" produces a DIFFERENT seed than the original concept
                # prompt — guaranteeing a different output image.
                call_kwargs = dict(
                    prompt=prompt,
                    image=resized,
                    strength=strength,
                    guidance_scale=0.0 if is_turbo else ProviderConfig.local_sdxl_guidance,
                    num_inference_steps=steps,
                    width=width,
                    height=height,
                )
                try:
                    import torch as _torch
                    # Seed from the condensed prompt (includes user overrides at position 1)
                    # so any change to design_notes or adds produces a different image.
                    _seed = int(hashlib.sha1(prompt.encode("utf-8")).hexdigest(), 16) % (2**32)
                    call_kwargs["generator"] = _torch.Generator().manual_seed(_seed)
                except Exception:
                    pass
                if negative_prompt:
                    call_kwargs["negative_prompt"] = negative_prompt

                print(f"LocalSDXLProvider: strength={strength:.2f}, steps={steps}, effective={round(steps*strength)}, has_override={has_user_override}")
                print(f"LocalSDXLProvider: prompt={repr(prompt)}")

                result = pipeline(**call_kwargs).images[0]
                locked_boxes = _extract_locked_boxes(instruction)
                if locked_boxes:
                    protection_mask = _build_protection_mask(width, height, locked_boxes)
                    if protection_mask is not None:
                        result = Image.composite(resized, result, protection_mask)
                else:
                    print("LocalSDXLProvider: no door/window/opening regions — nothing to protect.")
                output = io.BytesIO()
                result.save(output, format="JPEG", quality=90)
                cls._release_memory()
                return "data:image/jpeg;base64," + base64.b64encode(output.getvalue()).decode("ascii")
            except RuntimeError as exc:
                last_error = exc
                cls._release_memory()
                if "out of memory" not in str(exc).lower() and "mps" not in str(exc).lower():
                    raise LocalSDXLError(f"Local SDXL rendering failed: {exc}") from exc
                print(f"LocalSDXLProvider: attempt {attempt + 1} OOM at side={side}px, retrying smaller...")

        raise LocalSDXLError(
            "Local SDXL ran out of memory even at a reduced resolution. "
            "Try setting LOCAL_SDXL_MAX_SIDE=384 or LOCAL_SDXL_MODEL=stabilityai/sd-turbo "
            "in backend/.env for very constrained 8GB machines."
        ) from last_error

    @staticmethod
    def _sized(source, max_side: int) -> tuple[int, int]:
        longest = max(source.size)
        scale = min(1, max_side / longest)
        width = max(384, int(source.width * scale) // 8 * 8)
        height = max(384, int(source.height * scale) // 8 * 8)
        return width, height

    @staticmethod
    def _release_memory():
        try:
            import torch
            if torch.backends.mps.is_available():
                torch.mps.empty_cache()
        except Exception:
            pass