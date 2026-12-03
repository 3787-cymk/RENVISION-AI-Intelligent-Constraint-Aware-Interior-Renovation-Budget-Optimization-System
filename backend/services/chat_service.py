import os
import json
import httpx
import re
from dotenv import load_dotenv
from services.analysis_utils import slugify

load_dotenv()

GROQ_API_KEY = os.getenv("GROQ_API_KEY")

class ChatService:
    @staticmethod
    def _map_to_valid_categories(items: list, valid_categories: list) -> list:
        """
        Maps user synonyms and arbitrary item names to the exact catalog categories.
        """
        mapping = {
            "color": "paint",
            "colour": "paint",
            "paint": "paint",
            "painting": "paint",
            "walls": "paint",
            "wall paint": "paint",
            "wall color": "paint",
            "wall colour": "paint",
            "lights": "lighting",
            "light": "lighting",
            "lighting": "lighting",
            "wardrobe": "wardrobe",
            "almirah": "wardrobe",
            "cupboard": "wardrobe",
            "closet": "wardrobe",
            "bed": "bed",
            "flooring": "flooring",
            "floor": "flooring",
            "tiles": "flooring",
            "wood flooring": "flooring",
            "marble": "flooring",
            "chair": "chair",
            "recliner": "chair",
            "wicker chair": "chair",
            "stool": "chair",
            "desk": "desk",
            "table": "desk",
            "study table": "desk",
            "writing table": "desk",
            "decor": "decor",
            "mirror": "decor",
            "rug": "decor",
            "plants": "decor",
            "sofa": "sofa",
            "couch": "sofa",
            "tv console": "tv_console",
            "tv stand": "tv_console",
            "tv_console": "tv_console",
            "cabinets": "cabinets",
            "cabinet": "cabinets",
            "countertop": "countertop",
            "counter": "countertop"
        }
        mapped = set()
        for item in items:
            if not isinstance(item, str):
                continue
            item_lower = item.lower().strip()
            matched = False
            if item_lower in mapping:
                category = mapping[item_lower]
                if category in valid_categories:
                    mapped.add(category)
                    matched = True
            if not matched:
                # Substring matching against the REAL current categories (these come
                # from actual detected objects, e.g. "wall_light_fixture", not the old
                # fixed catalog names like "lighting") — this is the primary path now,
                # not just a fallback, since the hardcoded mapping above is frequently
                # stale against dynamically detected object slugs.
                for cat in valid_categories:
                    if cat in item_lower or item_lower in cat:
                        mapped.add(cat)
                        matched = True
                        break
            if not matched:
                # Last resort: loose word-overlap match (e.g. "wall light" vs
                # "wall_light_fixture" share "wall"/"light") instead of silently
                # dropping the item and leaving the user's instruction unapplied.
                item_words = set(item_lower.replace("_", " ").split())
                for cat in valid_categories:
                    cat_words = set(cat.replace("_", " ").split())
                    if item_words & cat_words:
                        mapped.add(cat)
                        break
        return list(mapped)

    @classmethod
    async def process_chat(
        cls,
        message: str,
        current_constraints: dict,
        room_analysis: dict,
        selected_idea: dict | None = None,
    ) -> tuple[str, dict]:
        """
        Processes a chat instruction from the user.
        Parses the intent and modifies the design constraints accordingly.
        Returns:
            - response_text: The AI's explanation of changes.
            - updated_constraints: The updated constraints dict.
        """
        message_lower = message.lower().strip()

        # Simple greetings/small-talk don't need an LLM round-trip at all, and
        # shouldn't depend on one succeeding -- handle them deterministically so
        # "hi" always gets a helpful, friendly reply instead of risking a parse
        # failure or a transient API error for a message with no instruction in it.
        if message_lower in ("hi", "hello", "hey", "hii", "helo", "yo", "sup") or len(message_lower) <= 3:
            return (
                "Hi! Tell me what you'd like to change -- for example: \"change the sofa\", "
                "\"remove the side table\", \"make it more minimalist\", or \"keep the bed but "
                "change the flooring\". I'll update your renovation plan accordingly.",
                current_constraints,
            )

        valid_categories = [
            obj.get("slug") or slugify(obj.get("name", ""))
            for obj in (room_analysis.get("actionable_objects") or [])
        ]
        if not valid_categories:
            valid_categories = [slugify(str(x)) for x in (room_analysis.get("detected_objects") or [])]

        # Try the real AI parser FIRST. Previously the rule-based canned-response
        # shortcuts ran before this and caught broad substrings ("cheap", "light",
        # "luxury", "premium") anywhere in the message — so "what's a cheap alternative
        # to teak" got the same scripted reply as "make it cheaper", regardless of what
        # was actually asked. The rule-based parser is now only a safety-net fallback
        # if Groq is unavailable or errors, not the first thing tried.
        if GROQ_API_KEY:
            try:
                concept_line = ""
                if selected_idea:
                    concept_line = (
                        f"\nThe design concept the user is currently viewing:\n"
                        f"- Title: {selected_idea.get('title')}\n"
                        f"- Direction: {selected_idea.get('direction')}\n"
                        f"- Key materials/furniture: {selected_idea.get('style_keywords')}\n"
                    )
                prompt = f"""
                You are the Renvision AI interior-design copilot for ONE specific room. Answer as a
                knowledgeable designer who can SEE this exact room, its current concept and budget.
                You do two things: (1) answer the user's question specifically for THIS room, and
                (2) when they ask for a change, output a structured update to their constraints.

                Current room details:
                - Type: {room_analysis.get('room_type')}
                - Dimensions: {room_analysis.get('dimensions', 'unknown')}
                - Current style: {room_analysis.get('current_style', 'unknown')}
                - Objects actually in the room: {room_analysis.get('detected_objects')}
                - Current selected style: {current_constraints.get('style')}
                - Current budget (INR): {current_constraints.get('budget')}
                {concept_line}
                Valid Catalog Categories (You must strictly use ONLY these exact names in keeps, changes, and removes arrays):
                {json.dumps(valid_categories)}

                Current constraints:
                {json.dumps(current_constraints, indent=2)}

                User message: "{message}"
                
                You must respond with a JSON object that updates the constraints.
                The JSON must match this structure:
                {{
                    "explanation": "A helpful, SPECIFIC reply grounded in THIS room, its detected objects, the current concept and budget. If the user asked a question (e.g. about colours, plants, layout, materials, cost), answer it concretely for this exact room and reference the actual detected objects/room type — do NOT give generic advice or tell them to use the sliders. If the user requested a change, confirm what you changed and why (e.g. 'I reduced the budget to ₹35,000 and upgraded lighting while keeping your existing wardrobe.'). 1-4 sentences, concrete, no filler.",
                    "budget": null | number (new budget value),
                    "style": null | string (e.g. "Modern Minimal", "Contemporary", "Scandinavian", "Luxury", "Industrial", "Warm Minimal", "Traditional"),
                    "priorities": null | {{
                        "storage": number (0 to 1),
                        "lighting": number (0 to 1),
                        "aesthetics": number (0 to 1),
                        "open_space": number (0 to 1),
                        "luxury": number (0 to 1),
                        "functionality": number (0 to 1)
                    }},
                    "keeps": null | ["list", "of", "items", "to", "keep"],
                    "changes": null | ["list", "of", "items", "to", "change"],
                    "removes": null | ["list", "of", "items", "to", "remove"],
                    "adds": null | [{{"name": "concrete furniture/decor item name", "estimated_cost": null | number}}],
                    "design_notes": null | string (ANY preference not covered by the fields above -- especially colour preferences/exclusions like "avoid green, use beige and blue tones" and specific swap requests like "replace the sofa with a leather one". This is the ONLY channel such preferences have to reach the actual render, so capture them whenever the user expresses one, even loosely.)
                }}
                
                IMPORTANT Rules for keeps, changes, and removes:
                1. Any items in the keeps, changes, or removes lists MUST be exact strings from the Valid Catalog Categories list.
                2. Do not use generic or arbitrary names (e.g., use "paint" instead of "colour" or "color"; use "chair" instead of "wicker chair").

                IMPORTANT Rules for "adds" -- this is critical, do not skip it:
                3. If the user's message asks to furnish, fill, add furniture to, or make a room
                   "comfy"/"lavish"/"cosy"/"usable" -- especially when the room currently has FEW
                   or NO detected furniture items (an empty or near-empty space) -- you MUST
                   populate "adds" with 3-6 concrete, real furniture/decor items appropriate for
                   THIS specific room type. Do not just repaint or retile an empty room and call
                   it renovated -- a real interior designer furnishes empty space.
                4. Match the items to the actual room type and the space available. For example:
                   a balcony -> outdoor/weather-appropriate seating (a 2-seater sofa or a hanging
                   swing chair), a small side table, potted plants, an outdoor rug, string/fairy
                   lights. A living room -> a sofa set, coffee table, TV console, area rug, floor
                   lamp. A study -> a desk, ergonomic chair, bookshelf, desk lamp. A bedroom ->
                   bed, wardrobe, nightstands, reading lamp. Use real judgement for the room type
                   given, don't default to generic "furniture."
                5. Each add item's name should be a short, concrete noun phrase (e.g. "hanging
                   swing chair", "outdoor 2-seater sofa", "potted areca palm"), not a vague
                   category like "furniture" or "decor".

                Set fields to null if they are not mentioned or affected by the user's message.
                Respond with valid raw JSON only. Do not wrap in markdown ```json.
                """

                url = "https://api.groq.com/openai/v1/chat/completions"
                headers = {
                    "Authorization": f"Bearer {GROQ_API_KEY}",
                    "Content-Type": "application/json"
                }
                payload = {
                    "model": "openai/gpt-oss-120b",
                    "messages": [{"role": "user", "content": prompt}],
                    "response_format": {"type": "json_object"},
                    "temperature": 0.2
                }
                
                async with httpx.AsyncClient() as client:
                    response = await client.post(url, json=payload, headers=headers, timeout=15.0)
                    if response.status_code == 200:
                        parsed_res = response.json()
                        content = parsed_res["choices"][0]["message"]["content"]
                        update_data = json.loads(content)
                        
                        # Apply updates
                        new_constraints = dict(current_constraints)
                        new_constraints.setdefault("keeps", [])
                        new_constraints.setdefault("changes", [])
                        new_constraints.setdefault("removes", [])
                        new_constraints.setdefault("adds", [])
                        new_constraints.setdefault("priorities", {})
                        if update_data.get("budget") is not None:
                            new_constraints["budget"] = float(update_data["budget"])
                        if update_data.get("style") is not None:
                            new_constraints["style"] = update_data["style"]
                        if update_data.get("priorities"):
                            new_constraints["priorities"] = {
                                **(new_constraints.get("priorities") or {}),
                                **update_data["priorities"],
                            }
                        # For keeps/changes/removes specifically: only overwrite when the LLM
                        # actually returned a non-empty list. LLMs frequently return "[]"
                        # instead of the requested "null" for fields the user's message
                        # didn't mention, even when explicitly told to use null — treating
                        # "is not None" as the check meant a message about ONE thing (e.g.
                        # "change the wall colour") could silently wipe out every OTHER item
                        # the user had previously marked to change via the Element Actions
                        # panel, because Groq returned "changes": [] instead of null for the
                        # untouched field. That's very likely why budget/style/luxury changes
                        # from chat seemed to have "no effect" or made designs look emptier —
                        # a later chat message could have already discarded the earlier
                        # change list without any visible error.
                        if update_data.get("keeps"):
                            new_constraints["keeps"] = cls._map_to_valid_categories(update_data["keeps"], valid_categories)
                        if update_data.get("changes"):
                            mapped = cls._map_to_valid_categories(update_data["changes"], valid_categories)
                            merged = list(new_constraints.get("changes") or [])
                            for cat in mapped:
                                if cat not in merged:
                                    merged.append(cat)
                                if cat in (new_constraints.get("keeps") or []):
                                    new_constraints["keeps"] = [c for c in new_constraints["keeps"] if c != cat]
                            new_constraints["changes"] = merged
                        if update_data.get("removes"):
                            mapped = cls._map_to_valid_categories(update_data["removes"], valid_categories)
                            merged = list(new_constraints.get("removes") or [])
                            for cat in mapped:
                                if cat not in merged:
                                    merged.append(cat)
                            new_constraints["removes"] = merged
                        if update_data.get("adds"):
                            # "adds" isn't a catalog category to validate against -- these are
                            # brand-new items (e.g. "outdoor swing chair") that by definition
                            # aren't in the room yet, so no category mapping applies here.
                            # Append to (not replace) any existing adds from prior turns.
                            existing_adds = list(new_constraints.get("adds") or [])
                            new_add_names = {
                                (a.get("name") if isinstance(a, dict) else str(a)).strip().lower()
                                for a in existing_adds
                            }
                            for item in update_data["adds"]:
                                name = (item.get("name") if isinstance(item, dict) else str(item) or "").strip()
                                if name and name.lower() not in new_add_names:
                                    existing_adds.append(
                                        {"name": name, "estimated_cost": item.get("estimated_cost") if isinstance(item, dict) else None}
                                    )
                                    new_add_names.add(name.lower())
                            new_constraints["adds"] = existing_adds
                        if update_data.get("design_notes"):
                            existing_notes = (new_constraints.get("design_notes") or "").strip()
                            new_note = str(update_data["design_notes"]).strip()
                            if new_note and new_note.lower() not in existing_notes.lower():
                                new_constraints["design_notes"] = (
                                    f"{existing_notes}; {new_note}".strip("; ") if existing_notes else new_note
                                )
                        
                        # Clean up overlaps: an item cannot be in keeps and changes/removes at the same time
                        new_constraints["keeps"] = [c for c in new_constraints["keeps"] if c not in new_constraints["changes"] and c not in new_constraints["removes"]]
                        new_constraints["changes"] = [c for c in new_constraints["changes"] if c not in new_constraints["keeps"] and c not in new_constraints["removes"]]
                        new_constraints["removes"] = [c for c in new_constraints["removes"] if c not in new_constraints["keeps"] and c not in new_constraints["changes"]]
                            
                        explanation = update_data.get("explanation", "I have updated your design constraints according to your request.")
                        return explanation, new_constraints
            except Exception as e:
                print(f"Failed to use Groq chat parser: {e}")

                # Default fallback if the LLM parser fails or no key is configured -- try the
        # regex-based rule parser (handles common phrasings like "make it cheaper",
        # "make it luxurious", "more light") before giving up with a fully generic
        # non-answer. This existed but was never actually being called.
        fallback = cls._parse_rules(message_lower, current_constraints)
        if fallback:
            return fallback

        return (
            "I heard your request, but couldn't confidently parse the specific change. "
            "Try being more specific — e.g. \"change the sofa\", \"make it cheaper\", "
            "\"add more lighting\", or \"remove the side table\".",
            current_constraints,
        )

    @classmethod
    def _parse_rules(cls, message: str, current_constraints: dict) -> tuple[str, dict] | None:
        """
        Regex-based parser for common demo scenarios.
        """
        new_constraints = json.loads(json.dumps(current_constraints)) # Deep copy
        
        # Scenario: Remove/avoid a colour (do NOT replace with beige by default)
        color_words = ("green", "blue", "red", "brown", "beige", "yellow", "orange", "pink", "grey", "gray", "gold")
        if any(w in message for w in ("remove", "avoid", "no more", "without")) and any(c in message for c in color_words):
            color_target = next((c for c in color_words if c in message), "unwanted")
            new_note = f"Strictly avoid {color_target}. Recolor or replace any {color_target} surfaces, textiles and plants. Do not default to beige unless asked."
            existing = new_constraints.get("design_notes") or ""
            new_constraints["design_notes"] = f"{existing}; {new_note}".strip("; ")
            explanation = (
                f"I'll remove {color_target} from the current concept — walls, furniture finishes and decor. "
                "The renovation plan and next image will use the remaining palette instead of a generic beige fallback."
            )
            return explanation, new_constraints

        # Scenario: generic "add X"
        add_match = re.search(r"\badd(?:\s+a|\s+an|\s+the)?\s+([a-z0-9][\w\s-]{1,40})", message)
        if add_match and "address" not in message:
            item_name = add_match.group(1).strip(" .")
            if item_name and item_name not in ("it", "this", "that"):
                existing_adds = list(new_constraints.get("adds") or [])
                names = {(a.get("name") if isinstance(a, dict) else str(a)).strip().lower() for a in existing_adds}
                if item_name.lower() not in names:
                    # Realistic cost estimates for common add items (INR)
                    _ADD_COSTS = {
                        "plant": 1200, "indoor plant": 1200, "potted plant": 1200,
                        "rug": 4500, "area rug": 4500, "carpet": 5000,
                        "lamp": 2500, "floor lamp": 3500, "table lamp": 2000,
                        "mirror": 2500, "wall mirror": 2500,
                        "shelf": 3000, "floating shelf": 3000,
                        "curtain": 3500, "curtains": 3500,
                        "painting": 2000, "artwork": 2000, "wall art": 2000,
                        "cushion": 800, "cushions": 1500, "throw pillow": 800,
                        "blanket": 1200, "throw": 1000,
                        "vase": 600, "planter": 1000,
                        "bookshelf": 5500, "bookcase": 5500,
                        "side table": 3500, "coffee table": 6000,
                        "desk chair": 7000, "chair": 4000,
                    }
                    item_cost = 1800  # default
                    for k, v in _ADD_COSTS.items():
                        if k in item_name.lower():
                            item_cost = v
                            break
                    existing_adds.append({"name": item_name, "estimated_cost": item_cost})
                new_constraints["adds"] = existing_adds
                existing = new_constraints.get("design_notes") or ""
                new_note = f"Actually place a {item_name} in leftover floor space so it is visible in the photo."
                new_constraints["design_notes"] = f"{existing}; {new_note}".strip("; ")
                explanation = f"I've added a {item_name} (est. ₹{item_cost:,}) to the renovation plan. It will appear in the next generated image."
                return explanation, new_constraints

        # Scenario: "Replace the wooden desk with a white desk" or similar swap
        replace_match = re.search(r"replace(?:\s+the)?\s+([a-z0-9][\w\s-]{1,30})", message)
        if replace_match or ("replace" in message and "desk" in message):
            target = "desk" if "desk" in message else replace_match.group(1).strip()
            new_note = f"Replace the existing {target} with a visibly different {target} that matches the current concept and any stated colour (e.g. white)."
            existing = new_constraints.get("design_notes") or ""
            new_constraints["design_notes"] = f"{existing}; {new_note}".strip("; ")
            slug = slugify(target) if False else target.split()[-1]
            from services.analysis_utils import slugify as _slugify
            slug = _slugify(target)
            if slug not in new_constraints.get("changes", []):
                new_constraints["changes"] = list(new_constraints.get("changes", [])) + [slug]
            if slug in new_constraints.get("keeps", []):
                new_constraints["keeps"].remove(slug)
            explanation = f"I've scheduled the {target} to be replaced. The plan and next renovation image will show the new piece."
            return explanation, new_constraints

        # Scenario: "Make it cheaper but keep the plants"
        if ("cheap" in message or "reduce" in message or "less" in message) and ("plant" in message or "plants" in message):
            current_b = new_constraints.get("budget", 50000.0)
            new_b = max(18000.0, current_b * 0.7)
            new_constraints["budget"] = float(round(new_b, -2))
            existing_adds = new_constraints.get("adds") or []
            if not any("plant" in str(a).lower() for a in existing_adds):
                new_constraints["adds"] = list(existing_adds) + [{"name": "Potted plants and planter", "estimated_cost": 1200}]
            new_note = "Keep all indoor plants and botanical accents while using budget-friendly materials for furniture and finishes."
            existing = new_constraints.get("design_notes") or ""
            new_constraints["design_notes"] = f"{existing}; {new_note}".strip("; ")
            explanation = f"I've lowered your budget from ₹{int(current_b):,} to ₹{int(new_b):,} by selecting more cost-effective furniture finishes and lighting, while explicitly preserving all plants and greenery in the space."
            return explanation, new_constraints

        # Scenario: "Make it cheaper but don't reduce storage" or generic cheap request
        if "cheap" in message or "less cost" in message or "reduce budget" in message or "under 35" in message or "lower budget" in message:
            current_b = new_constraints.get("budget", 50000.0)
            new_b = 35000.0 if current_b > 40000 else max(15000.0, current_b * 0.75)
            new_constraints["budget"] = float(new_b)
            if "storage" in message:
                new_constraints["priorities"]["storage"] = 1.0
                new_constraints["priorities"]["aesthetics"] = 0.6
            explanation = (
                f"I've reduced your budget to ₹{int(new_b):,}. "
                "I will optimize costs by downgrading decorative accent wall treatments and luxury light fixtures to budget-friendly alternatives, "
                "while preserving essential functional furniture."
            )
            return explanation, new_constraints

        # Scenario: "Make it luxurious" or "Luxury makeover"
        if "luxury" in message or "luxurious" in message or "makeover" in message or "premium" in message:
            new_constraints["style"] = "Luxury"
            new_constraints["priorities"]["luxury"] = 1.0
            new_constraints["priorities"]["aesthetics"] = 0.9
            new_constraints["budget"] = max(new_constraints["budget"], 90000.0)
            
            explanation = (
                "I've upgraded your room style to Luxury and set priorities for aesthetics to high. "
                "To satisfy this dream configuration, I've adjusted the target budget to ₹90,000. "
                "This will unlock premium wood panelling, ambient backlit mirrors, and high-end smart track lighting."
            )
            return explanation, new_constraints

        # Scenario: "Focus on lighting" or "More lights"
        if "light" in message or "bright" in message:
            new_constraints["priorities"]["lighting"] = 1.0
            if "lighting" in new_constraints.get("keeps", []):
                new_constraints["keeps"].remove("lighting")
            if "lighting" not in new_constraints.get("changes", []):
                new_constraints["changes"] = list(new_constraints.get("changes", [])) + ["lighting"]
                
            explanation = (
                "I have set your lighting priority to the maximum and added lighting to the change list. "
                "The optimizer will now select the best available ambient and task lighting within your budget."
            )
            return explanation, new_constraints

        return None
