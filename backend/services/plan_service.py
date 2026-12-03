import json
from providers.config import ProviderConfig
from providers.reasoning_provider import ReasoningProvider, ReasoningError
from services.analysis_utils import object_label, object_slug, summarize_architecture, summarize_interior
from services.catalog_service import CatalogService


# Default furnishing for a room detected with little/no existing furniture -- used both
# as guidance for the LLM planner (sparse_block above) and as a hard fallback here when
# the LLM planner is unavailable. Without this, an empty balcony/study/etc. previously
# got a "renovation" that only repainted walls, since there was nothing else to act on.
DEFAULT_ROOM_FURNISHING = {
    "balcony": ["Outdoor 2-seater sofa", "Hanging swing chair", "Small side table", "Potted plants", "Outdoor rug"],
    "terrace": ["Outdoor lounge chairs", "Small side table", "Potted plants", "Outdoor rug", "String lights"],
    "living_room": ["Sofa set", "Coffee table", "TV console", "Area rug", "Floor lamp"],
    "living": ["Sofa set", "Coffee table", "TV console", "Area rug", "Floor lamp"],
    "study": ["Study desk", "Ergonomic chair", "Bookshelf", "Desk lamp"],
    "office": ["Office desk", "Ergonomic chair", "Bookshelf", "Desk lamp"],
    "bedroom": ["Bed", "Wardrobe", "Nightstand", "Reading lamp"],
    "dining_room": ["Dining table", "Dining chairs", "Sideboard/cabinet", "Pendant light"],
    "dining": ["Dining table", "Dining chairs", "Sideboard/cabinet", "Pendant light"],
    "kitchen": ["Modular cabinets", "Countertop", "Overhead storage", "Task lighting"],
    "hallway": ["Console table", "Wall mirror", "Runner rug", "Wall sconces"],
}


class PlanService:
    """Builds renovation plans for the ACTUAL detected room — never a stock room type catalog."""

    @classmethod
    async def propose_item_options(cls, analysis: dict, constraints: dict) -> list[dict]:
        actionable = analysis.get("actionable_objects") or []
        adds = [a for a in (constraints.get("adds") or []) if str(a).strip()]
        style = constraints.get("style") or "Modern Minimal"
        budget = constraints.get("budget", 50000)
        keeps = [str(x).lower() for x in constraints.get("keeps") or []]
        changes = [str(x).lower() for x in constraints.get("changes") or []]
        removes = [str(x).lower() for x in constraints.get("removes") or []]
        priorities = constraints.get("priorities") or {}

        try:
            actionable_slugs = [a.get("slug") or object_slug(a) for a in actionable]
            catalog_sample = CatalogService.sample_for_prompt(actionable_slugs, style)
            catalog_block = ""
            if catalog_sample:
                catalog_block = f"""
REFERENCE CATALOG (real priced examples for this style, INR — use these as a realistic
pricing anchor; your item names don't have to match exactly, but stay in this price range
for comparable quality):
{json.dumps(catalog_sample, indent=2)}
"""

            # A room with little/no detected furniture (an empty balcony, an unfurnished
            # study, etc.) previously got a "renovation" that only repainted/retiled --
            # because the rules below explicitly forbade adding furniture unless the user
            # asked for it by name. That's backwards: a real interior designer's first job
            # on an empty space IS to furnish it. Detect that case and require it here.
            # Count actual FURNITURE specifically, not surfaces (wall paint, flooring,
            # ceiling paint). A balcony with 3 surface items but zero furniture previously
            # slipped past a naive "len(actionable) <= 1" check, since 3 surfaces > 1 --
            # even though the room genuinely has nothing to sit/store on. That's why an
            # empty balcony kept coming back empty even with the sparse-room fix in place.
            furniture_count = sum(1 for a in actionable if a.get("group") in ("furniture", "fixtures", "decor"))
            is_sparse = furniture_count == 0
            sparse_block = ""
            if is_sparse:
                sparse_block = f"""
IMPORTANT — this {analysis.get("room_type") or "room"} has little to no existing furniture
detected. A renovation of an empty/near-empty space MUST include furnishing it, not just
repainting walls or flooring. Propose 3-6 concrete, real, room-type-appropriate furniture/decor
ADD items even though the user didn't explicitly list them — use genuine judgement for what this
specific room type actually needs. For example: a balcony needs weather-appropriate seating (an
outdoor sofa or a hanging swing chair), a small side table, potted plants, an outdoor rug, and/or
string lights. A living room needs a sofa set, coffee table, TV console or shelving, and a rug. A
study needs a desk, an ergonomic chair, a bookshelf, and a desk lamp. Use real product-style names,
not generic placeholders. These go in the plan with action "add", exactly like any other item.
"""

            prompt = f"""
You are a renovation planner. Plan a renovation for THIS specific photographed room.
Do not convert it into a different room type.
Do not invent architectural features.

Detected room type: {analysis.get("room_type")}
Current style: {analysis.get("current_style")}
User style target: {style}
Budget (INR): {budget}
User priorities: {json.dumps(priorities)}
KEEP (do not replace these objects): {json.dumps(keeps)}
CHANGE (redesign/replace these objects in place): {json.dumps(changes)}
REMOVE (remove only these objects): {json.dumps(removes)}
ADD (place intelligently in leftover space): {json.dumps(adds)}
USER DESIGN NOTES (apply strictly, overriding any KEEP item's colour/material if it conflicts): {constraints.get("design_notes") or "(none)"}
{catalog_block}
{sparse_block}
Architecture that MUST remain (do not budget as furniture replacements):
{chr(10).join(summarize_architecture(analysis)) or "(see image analysis)"}

Interior objects actually present:
{chr(10).join(summarize_interior(analysis)) or "(see image analysis)"}

Return JSON:
{{
  "items": [
    {{
      "category": "slug matching the object type (e.g. sofa, desk, wall_paint)",
      "object_name": "detected object name",
      "action": "keep|change|remove|add",
      "reason": "why this item is in the plan",
      "priority": "must|good|optional",
      "tiers": [
        {{"tier": "budget", "name": "specific product/finish name", "cost": 1234, "aesthetics": 1-10, "storage": 0-10, "functionality": 1-10, "description": "..."}},
        {{"tier": "recommended", "name": "...", "cost": 2345, "aesthetics": 1-10, "storage": 0-10, "functionality": 1-10, "description": "..."}},
        {{"tier": "dream", "name": "...", "cost": 3456, "aesthetics": 1-10, "storage": 0-10, "functionality": 1-10, "description": "..."}}
      ]
    }}
  ]
}}

Rules:
- Only include CHANGE/REMOVE/ADD items plus any detected replaceable object the user did not lock as KEEP.
- KEEP items should still appear with a single kept tier cost 0.
- REMOVE items have a single none tier cost 0.
- ADD items must be objects the user asked to add, OR items this room genuinely needs per the
  sparse-room guidance above, placed in leftover space, not new architecture.
- Costs are INR estimates for a typical Indian home renovation.
- Do not add a sofa or bed the room doesn't need UNLESS: a sofa/bed (or equivalent) was already
  detected, the user explicitly ADDed it, OR the sparse-room guidance above applies to this room.
- Do not change windows or doors.
"""
            data = await ReasoningProvider.complete_json(prompt)
            items = data.get("items") if isinstance(data, dict) else None
            if items:
                return cls._normalize_proposed_items(items, analysis, constraints)
        except (ReasoningError, Exception) as exc:
            print(f"PlanService LLM proposal unavailable, using analysis-derived options: {exc}")

        return cls._local_item_options(analysis, constraints, actionable, adds, keeps, changes, removes, style)

    @classmethod
    def _normalize_proposed_items(cls, items: list, analysis: dict, constraints: dict) -> list[dict]:
        normalized = []
        for item in items:
            if not isinstance(item, dict):
                continue
            category = object_slug({"type": item.get("category") or item.get("object_name")})
            action = (item.get("action") or "change").lower()
            tiers = item.get("tiers") or []
            if action == "keep":
                tiers = [cls._kept_tier(category, item.get("object_name") or category)]
            elif action == "remove":
                tiers = [cls._removed_tier(category, item.get("object_name") or category)]
            normalized.append({
                "category": category,
                "object_name": item.get("object_name") or category,
                "action": action,
                "reason": item.get("reason") or "",
                "priority": item.get("priority") or "good",
                "tiers": [
                    {
                        "id": f"{category}_{t.get('tier', 'budget')}",
                        "name": t.get("name") or f"{t.get('tier', 'budget').title()} {item.get('object_name') or category}",
                        "tier": t.get("tier", "budget"),
                        "cost": int(t.get("cost") or 0),
                        "aesthetics": int(t.get("aesthetics") or 5),
                        "storage": int(t.get("storage") or 0),
                        "functionality": int(t.get("functionality") or 5),
                        "description": t.get("description") or item.get("reason") or "",
                        "category": category,
                    }
                    for t in tiers
                    if isinstance(t, dict)
                ],
            })
        return normalized or cls._local_item_options(
            analysis,
            constraints,
            analysis.get("actionable_objects") or [],
            constraints.get("adds") or [],
            [str(x).lower() for x in constraints.get("keeps") or []],
            [str(x).lower() for x in constraints.get("changes") or []],
            [str(x).lower() for x in constraints.get("removes") or []],
            constraints.get("style") or "Modern Minimal",
        )

    @classmethod
    def _local_item_options(cls, analysis, constraints, actionable, adds, keeps, changes, removes, style):
        options = []
        seen = set()

        # Same sparse-room protection as the LLM path, for when the LLM planner is
        # unavailable (quota exhausted, network error, etc.).
        # Same furniture-specific sparse check as the LLM path above.
        furniture_count = sum(1 for a in actionable if a.get("group") in ("furniture", "fixtures", "decor"))
        if furniture_count == 0 and not adds:
            room_type_raw = (analysis.get("room_type") or "").lower().replace(" ", "_")
            defaults = None
            for key, items in DEFAULT_ROOM_FURNISHING.items():
                if key in room_type_raw or room_type_raw in key:
                    defaults = items
                    break
            if defaults:
                adds = list(adds) + list(defaults)

        for obj in actionable:
            slug = obj.get("slug") or object_slug(obj)
            if slug in seen:
                continue
            seen.add(slug)
            name = obj.get("name") or slug
            key = slug
            name_l = name.lower()
            if key in removes or name_l in removes:
                options.append({
                    "category": slug,
                    "object_name": name,
                    "action": "remove",
                    "reason": "User asked to remove this object.",
                    "priority": "must",
                    "tiers": [cls._removed_tier(slug, name)],
                })
            elif key in keeps or name_l in keeps:
                options.append({
                    "category": slug,
                    "object_name": name,
                    "action": "keep",
                    "reason": "User asked to keep this object as-is.",
                    "priority": "must",
                    "tiers": [cls._kept_tier(slug, name)],
                })
            else:
                forced = key in changes or name_l in changes
                options.append({
                    "category": slug,
                    "object_name": name,
                    "action": "change",
                    "reason": f"Redesign the existing {name} in place for a {style} look.",
                    "priority": "must" if forced else "good",
                    "tiers": cls._generic_tiers(slug, name, style, include_keep=not forced),
                })

        for add_item in adds:
            if isinstance(add_item, dict):
                trimmed = str(add_item.get("name") or "").strip()
                requested_cost = add_item.get("estimated_cost")
            else:
                trimmed = str(add_item).strip()
                requested_cost = None
            if not trimmed:
                continue
            slug = object_slug({"type": trimmed})
            tiers = cls._generic_tiers(f"add_{slug}", trimmed, style, include_keep=False, add_on=True)
            if requested_cost:
                # Honor a user/chat-supplied cost estimate instead of the generic default.
                for t in tiers:
                    if t.get("tier") == "recommended":
                        t["cost"] = float(requested_cost)
            options.append({
                "category": f"add_{slug}",
                "object_name": trimmed,
                "action": "add",
                "reason": f"User requested adding {trimmed} into leftover space in this room.",
                "priority": "good",
                "tiers": tiers,
            })
        return options

    @staticmethod
    def _kept_tier(category: str, name: str) -> dict:
        return {
            "id": f"{category}_kept",
            "name": f"Existing {name}",
            "tier": "kept",
            "cost": 0,
            "aesthetics": 4,
            "storage": 3,
            "functionality": 5,
            "description": "Kept original object.",
            "category": category,
        }

    @staticmethod
    def _removed_tier(category: str, name: str) -> dict:
        return {
            "id": f"{category}_removed",
            "name": f"Removed {name}",
            "tier": "none",
            "cost": 0,
            "aesthetics": 0,
            "storage": 0,
            "functionality": 0,
            "description": "Removed from the room.",
            "category": category,
        }

    @staticmethod
    def _generic_tiers(slug: str, name: str, style: str, include_keep: bool = False, add_on: bool = False) -> list[dict]:
        # Real, priced catalog data beats a formulaic seeded-random placeholder — use it
        # whenever this object category and style have actual catalog entries.
        if not add_on:
            catalog_tiers = CatalogService.tiers_for(slug, style)
            if catalog_tiers:
                tiers = []
                if include_keep:
                    tiers.append({
                        "id": f"{slug}_kept",
                        "name": f"Existing {name}",
                        "tier": "kept",
                        "cost": 0,
                        "aesthetics": 4,
                        "storage": 2,
                        "functionality": 4,
                        "description": "Keep the current item.",
                        "category": slug,
                    })
                for t in catalog_tiers:
                    tiers.append({
                        "id": f"{slug}_{t['tier']}",
                        "name": t["name"],
                        "tier": t["tier"],
                        "cost": t["cost"],
                        "aesthetics": t["aesthetics"],
                        "storage": t["storage"],
                        "functionality": t["functionality"],
                        "description": t["description"],
                        "category": slug,
                    })
                return tiers

        # Realistic Indian market price ranges per furniture type (INR).
        # These are the fallback when the CSV catalog has no entry for this slug.
        _PRICE_RANGES = {
            "bed": (9000, 22000, 48000),
            "wardrobe": (11000, 24000, 52000),
            "sofa": (14000, 32000, 68000),
            "couch": (14000, 32000, 68000),
            "sectional": (18000, 42000, 90000),
            "dining_table": (8000, 20000, 45000),
            "dining_chair": (2500, 6000, 14000),
            "coffee_table": (4000, 10000, 22000),
            "office_desk": (5000, 12000, 28000),
            "desk": (5000, 12000, 28000),
            "chair": (3000, 7500, 17000),
            "armchair": (5000, 12000, 26000),
            "tv_console": (6000, 15000, 32000),
            "bookshelf": (4500, 11000, 24000),
            "bookcase": (4500, 11000, 24000),
            "shelf": (2500, 6000, 13000),
            "nightstand": (2500, 6000, 14000),
            "side_table": (2000, 5000, 12000),
            "rug": (2500, 6000, 15000),
            "carpet": (3000, 8000, 18000),
            "curtain": (2000, 5500, 12000),
            "lighting": (1500, 4500, 12000),
            "lamp": (1200, 3500, 9000),
            "plant": (800, 2000, 5000),
            "paint": (3500, 9000, 18000),
            "flooring": (8000, 20000, 45000),
            "tiles": (7000, 18000, 40000),
            "decor": (1000, 3000, 8000),
            "mirror": (1500, 4000, 10000),
            "dresser": (7000, 17000, 38000),
        }
        # Match slug to price range; fall back to a generic midrange
        price_budget, price_rec, price_dream = _PRICE_RANGES.get("desk", (6000, 15000, 32000))
        for key, prices in _PRICE_RANGES.items():
            if key in slug:
                price_budget, price_rec, price_dream = prices
                break
        if add_on:
            # Add-on items (user-requested additions) use the budget tier price only
            price_budget = max(800, price_budget // 2)
        tiers = []
        if include_keep:
            tiers.append({
                "id": f"{slug}_kept",
                "name": f"Existing {name}",
                "tier": "kept",
                "cost": 0,
                "aesthetics": 4,
                "storage": 2,
                "functionality": 4,
                "description": "Keep the current item.",
                "category": slug,
            })
        tiers.extend([
            {
                "id": f"{slug}_budget",
                "name": f"Budget {style} {name}",
                "tier": "budget",
                "cost": price_budget,
                "aesthetics": 5,
                "storage": 3,
                "functionality": 6,
                "description": f"Affordable {style.lower()} replacement for the existing {name}. ~₹{price_budget:,}",
                "category": slug,
            },
            {
                "id": f"{slug}_recommended",
                "name": f"Quality {style} {name}",
                "tier": "recommended",
                "cost": price_rec,
                "aesthetics": 8,
                "storage": 5,
                "functionality": 8,
                "description": f"Better materials and styling for the {name} in this room. ~₹{price_rec:,}",
                "category": slug,
            },
            {
                "id": f"{slug}_dream",
                "name": f"Premium {style} {name}",
                "tier": "dream",
                "cost": price_dream,
                "aesthetics": 10,
                "storage": 6,
                "functionality": 9,
                "description": f"High-end {style.lower()} redesign of the {name}. ~₹{price_dream:,}",
                "category": slug,
            },
        ])
        return tiers

    @classmethod
    async def propose_design_directions(cls, analysis: dict, constraints: dict, count: int | None = None) -> list[dict]:
        n = count or ProviderConfig.idea_count
        style = constraints.get("style") or "Modern Minimal"
        room_type = analysis.get("room_type") or "room"
        try:
            data = await ReasoningProvider.complete_json(f"""
You are an award-winning interior designer creating {n} radically DIFFERENT renovation CONCEPTS for this exact {room_type}.
Each concept must represent a completely distinct aesthetic archetype, layout, color palette, and material story.

The room's architectural shell (walls, windows, doors, ceiling, camera angle) must remain recognizable, BUT the interior furnishings, silhouettes, materials, colors, lighting, rugs, and decor must be COMPLETELY REDESIGNED.

User selected target style: {style}.
User design notes (must incorporate strictly): {constraints.get("design_notes") or "(none)"}
Detected objects currently in the room: {json.dumps(analysis.get('detected_objects') or [])}

CRITICAL DIVERSITY REQUIREMENT:
Generate exactly {n} concepts. Do NOT make them all variations of the same style.
Do NOT use the same wood tones, same plants, or same seating in every concept.
HARD RULE: no two concepts may share the same dominant wall/surface color.
HARD RULE: do NOT automatically add green plants or warm beige to every concept.
HARD RULE: do NOT use brown wooden furniture as the default in every concept.

Assign each concept to one of these 7 distinct aesthetic directions:
1. Concept 1: "{style}" — The flagship realization of the user's selected style.
2. Concept 2: "Japandi Zen" — Warm taupe walls, natural linen, pale ash wood, matte black accents. NO green plants, NO beige, NO warm wood browns.
3. Concept 3: "Industrial Loft" — Charcoal grey + concrete walls, black iron frames, rust-orange leather accents, Edison lighting. NO pastels, NO floral, NO warm beige.
4. Concept 4: "Opulent Luxury" — Deep navy or charcoal walls, polished marble, brushed brass/gold, emerald or burgundy velvet. NO beige, NO brown wood, NO plants.
5. Concept 5: "Coastal Fresh" — Ocean blue + crisp white walls, sandy beige textiles, driftwood or white-painted furniture, rattan, bright airy light. NO dark colors, NO brown, NO heavy metals.
6. Concept 6: "Colorful Bold" — Cobalt blue, mustard yellow, or terracotta as the dominant wall and furniture color. Saturated, high-contrast palette. NO brown, NO beige, NO green plants.
7. Concept 7: "Modern Monochrome" — All-white OR all-charcoal OR all-sage palette, one material (concrete/lacquer/linen), geometric minimal furniture. NO mixed colors, NO ornate details.

FOR EMPTY BALCONIES/TERRACES:
Each concept MUST completely furnish the balcony into a functional, inviting outdoor living room (seating like outdoor sofa, hanging swing chair, or bistro set + table + planters/greenery + floor decking/rug/turf + lighting + decor).

Return JSON:
{{
  "ideas": [
    {{
      "id": "idea_1",
      "title": "short evocative title",
      "direction": "3-4 sentence design direction describing mood, palette, specific furniture silhouettes, arrangement, lighting, and standout materials",
                    "style_keywords": "distinct colors, materials, furniture silhouettes, lighting and layout details (e.g. 'deep emerald velvet sofa, brass chandelier, polished marble coffee table, herringbone rug, off-white walls')",
                    "palette": ["DOMINANT_COLOR", "SECONDARY_COLOR", "ACCENT_COLOR"],
                    "avoid": ["colors/materials NOT to use in this concept — be specific, e.g. brown wood, green plants, beige, warm tones"],
                    "lighting": "specific lighting for THIS concept only (e.g. brass chandelier / paper lantern / Edison track / cool daylight / hidden LED)",
                    "furniture": "specific furniture silhouettes unique to this concept"
    }}
  ]
}}
""")
            ideas = data.get("ideas") if isinstance(data, dict) else None
            if ideas:
                cleaned = []
                for idx, idea in enumerate(ideas[:n]):
                    cleaned.append({
                        "id": idea.get("id") or f"idea_{idx+1}",
                        "title": idea.get("title") or f"{style} Concept {idx+1}",
                        "direction": idea.get("direction") or style,
                        "style_keywords": idea.get("style_keywords") or style,
                        "palette": idea.get("palette") or [],
                        "avoid": idea.get("avoid") or [],
                        "lighting": idea.get("lighting") or "",
                        "furniture": idea.get("furniture") or idea.get("style_keywords") or "",
                    })
                return cls._enforce_concept_diversity(cleaned, room_type, style, n)
        except Exception as exc:
            print(f"Design direction proposal failed, using local variations: {exc}")

        concepts = cls._fallback_concepts(room_type, style)
        return cls._enforce_concept_diversity(
            [
                {
                    "id": f"idea_{i+1}",
                    "title": concepts[i % len(concepts)][0],
                    "direction": concepts[i % len(concepts)][1],
                    "style_keywords": concepts[i % len(concepts)][2],
                    "palette": concepts[i % len(concepts)][3],
                    "avoid": concepts[i % len(concepts)][4],
                }
                for i in range(n)
            ],
            room_type,
            style,
            n,
        )

    @staticmethod
    def _dominant_color_key(palette: list) -> str:
        if not palette:
            return ""
        text = str(palette[0]).lower()
        for token in (
            "navy", "cobalt", "ocean", "blue", "charcoal", "grey", "gray", "black",
            "white", "ivory", "taupe", "beige", "oak", "teak", "brown", "terracotta",
            "mustard", "yellow", "emerald", "sage", "green", "brass", "gold", "rust",
            "cognac", "orange", "pink", "burgundy",
        ):
            if token in text:
                return token
        return text.split()[0] if text.split() else text

    @classmethod
    def _enforce_concept_diversity(cls, ideas: list, room_type: str, style: str, n: int) -> list[dict]:
        fallbacks = cls._fallback_concepts(room_type, style)
        used_keys = set()
        used_titles = set()
        out = []
        for i in range(n):
            idea = dict(ideas[i]) if i < len(ideas) else {}
            key = cls._dominant_color_key(idea.get("palette") or [])
            title = (idea.get("title") or "").strip().lower()
            # Replace if: no palette, duplicate colour key, OR duplicate title
            needs_replace = (not idea.get("palette")) or (key in used_keys) or (title in used_titles)
            if needs_replace:
                fb = fallbacks[i % len(fallbacks)]
                fb_key = cls._dominant_color_key(fb[3])
                # Walk fallbacks until we find an unused dominant colour AND title.
                for offset in range(len(fallbacks)):
                    cand = fallbacks[(i + offset) % len(fallbacks)]
                    cand_key = cls._dominant_color_key(cand[3])
                    cand_title = cand[0].strip().lower()
                    if cand_key not in used_keys and cand_title not in used_titles:
                        fb = cand
                        fb_key = cand_key
                        break
                idea = {
                    "id": idea.get("id") or f"idea_{i+1}",
                    "title": fb[0],
                    "direction": fb[1],
                    "style_keywords": fb[2],
                    "palette": fb[3],
                    "avoid": fb[4],
                    "lighting": "",
                    "furniture": fb[2],
                }
                key = fb_key
                title = fb[0].strip().lower()
            idea.setdefault("id", f"idea_{i+1}")
            idea["furniture"] = idea.get("furniture") or idea.get("style_keywords") or ""
            if not idea.get("lighting"):
                kw = (idea.get("style_keywords") or "").lower()
                if "edison" in kw or "track" in kw:
                    idea["lighting"] = "exposed Edison bulbs and black track lighting"
                elif "lantern" in kw or "paper" in kw:
                    idea["lighting"] = "paper lantern and soft ambient light"
                elif "chandelier" in kw or "brass" in kw or "gold" in kw:
                    idea["lighting"] = "brass chandelier and warm accent lamps"
                elif "led" in kw or "linear" in kw:
                    idea["lighting"] = "hidden linear LED lighting"
                elif "daylight" in kw or "bright" in kw or "coastal" in kw:
                    idea["lighting"] = "bright airy natural daylight"
                else:
                    idea["lighting"] = f"lighting unique to {idea.get('title') or 'this concept'}"
            used_keys.add(key)
            used_titles.add(title)
            out.append(idea)
        return out

    @classmethod
    def stylize_plan_for_idea(cls, plan_items: list, idea: dict | None) -> list[dict]:
        """Rewrite visible item names so THIS concept's materials reach the renderer."""
        if not idea:
            return [dict(item) for item in (plan_items or [])]
        palette = idea.get("palette") or []
        lead = palette[0] if palette else ""
        keywords = idea.get("style_keywords") or idea.get("furniture") or idea.get("title") or ""
        furniture = idea.get("furniture") or keywords
        lighting = idea.get("lighting") or ""
        styled = []
        for item in plan_items or []:
            it = dict(item)
            if it.get("tier") not in ("kept", "none") and it.get("category") != "idea_physical_design":
                base = it.get("name") or it.get("category") or "item"
                # Avoid "Budget Modern Sofa" looking identical across concepts.
                if lead and lead.lower() not in str(base).lower():
                    it["name"] = f"{lead} {base}"
                extra = " ".join(p for p in (furniture, lighting, keywords) if p)
                if extra:
                    it["description"] = f"{extra}. {it.get('description') or ''}".strip()
                if it.get("decision") in (None, "", "REPLACE") and it.get("tier") == "budget":
                    it["decision"] = "DOWNGRADE"
            styled.append(it)
        return styled

    # Room-type-aware fallback concepts across 7 radically distinct aesthetics.
    # Each entry: (title, direction, style_keywords, palette[3], avoid[])
    # palette = [dominant_color, secondary_color, accent_color]
    # avoid   = colors/materials that must NOT appear in this concept's render
    _BALCONY_CONCEPTS = [
        (
            "Luxury Outdoor Lounge",
            "A high-end penthouse outdoor lounge with deep cushioned seating, warm brass lanterns, and layered rugs.",
            "deep charcoal L-shaped outdoor sectional sofa, rich teak coffee table, large ceramic planters, layered woven outdoor rug in terracotta, brass lanterns, warm perimeter string lights",
            ["charcoal", "teak brown", "brass gold"],
            ["green plants", "beige", "white plastic furniture", "pastel colors"],
        ),
        (
            "Boho Swing Haven",
            "A relaxed bohemian sanctuary with a hanging macrame swing, terracotta tones, and warm amber lanterns.",
            "hanging macrame egg swing chair, rattan lounge side chair, woven kilim rug in rust and mustard, terracotta planters, floor poufs, Moroccan punched-tin lanterns, cascading trailing vines",
            ["terracotta orange", "mustard yellow", "rust red"],
            ["grey", "white", "chrome metal", "modern geometric"],
        ),
        (
            "Coastal Blue Retreat",
            "A breezy ocean-blue outdoor space with white furniture, sandy textiles, and driftwood accents.",
            "white slatted outdoor loveseat, ocean blue cushions, sandy beige jute rug, driftwood side table, white ceramic planters, nautical rope details, bright daylight",
            ["ocean blue", "crisp white", "sandy beige"],
            ["brown wood", "dark colors", "heavy metals", "terracotta", "warm orange"],
        ),
        (
            "Parisian Café Balcony",
            "A charming Parisian morning-coffee balcony with black iron bistro furniture and navy-stripe textiles.",
            "black wrought-iron round bistro table, two woven rattan bistro chairs, navy-and-white striped outdoor runner rug, potted olive and lemon trees, warm Edison cafe bulb lights",
            ["navy blue", "black iron", "white stripe"],
            ["brown wood", "beige", "terracotta", "warm orange tones"],
        ),
        (
            "Japandi Zen Deck",
            "A serene, minimalist Japanese-Scandinavian outdoor retreat with matte black accents and natural stone.",
            "interlocking teak deck tiles, low cedar platform seating with off-white weatherproof cushions, smooth river rock border, dark ceramic planters, Japanese paper lantern, bamboo screen",
            ["warm taupe", "off-white", "matte black"],
            ["bright colors", "green plants", "warm orange", "ornate patterns", "metallic gold"],
        ),
        (
            "Modern Monochrome Terrace",
            "A sleek all-grey contemporary terrace with charcoal furniture and hidden linear LED lighting.",
            "matte charcoal aluminum modular loveseat, low concrete cube coffee table, dark grey geometric planters, monochrome geometric outdoor rug, hidden linear LED deck lighting, polished concrete floor",
            ["charcoal grey", "concrete grey", "white accent"],
            ["brown", "warm wood", "green plants", "terracotta", "gold", "colorful cushions"],
        ),
        (
            "Bold Cobalt Sunset",
            "A vibrant cobalt-and-mustard outdoor terrace with Moroccan-inspired tiles and brass lamps.",
            "cobalt blue outdoor cushions on low seating, mustard yellow accent poufs, mosaic tile accent table in cobalt and gold, bold geometric rug, brass Moroccan floor lamps, white rendered walls",
            ["cobalt blue", "mustard yellow", "brass gold"],
            ["brown wood", "green plants", "beige", "neutral grey", "cool grey"],
        ),
    ]

    _BEDROOM_CONCEPTS = [
        (
            "Modern Contemporary",
            "A sleek, charcoal-and-white bedroom with floating oak furniture, architectural lighting, and a textured grey rug.",
            "floating light-oak platform bed, charcoal upholstered wall panel, white walls, low-profile oak nightstands, textured charcoal wool rug, slim brushed-steel pendant lights",
            ["charcoal grey", "light oak", "white"],
            ["brown wood", "green plants", "warm beige", "terracotta", "gold ornate details"],
        ),
        (
            "Japandi Zen",
            "Low, natural, uncluttered bedroom blending Japanese and Nordic calm — warm taupe, pale ash, matte black.",
            "low natural ash platform bed, unbleached linen bedding in warm taupe, braided jute area rug, floating minimalist nightstands in pale ash, matte black rice-paper pendant lamp, single ceramic vessel",
            ["warm taupe", "pale ash wood", "matte black"],
            ["green plants", "bright colors", "ornate patterns", "gold", "warm orange", "beige-brown"],
        ),
        (
            "Industrial Loft",
            "Urban warehouse bedroom with charcoal walls, black steel frames, and rust-orange leather accents.",
            "black steel pipe bed frame, charcoal concrete-effect feature wall, aged cognac leather accent chair, dark walnut nightstands, black iron track spotlights, Edison bedside lamps",
            ["charcoal grey", "black iron", "rust cognac"],
            ["pastel colors", "floral patterns", "warm beige", "white-washed wood", "green plants"],
        ),
        (
            "Opulent Luxury Hotel",
            "Five-star boutique hotel bedroom in deep navy with emerald velvet, marble, and polished brass.",
            "tall emerald green velvet tufted headboard, deep navy walls, polished Calacatta marble nightstands, brushed brass accent lamps, plush silk duvet in ivory, crystal wall sconces, gold vanity bench",
            ["deep navy blue", "emerald green", "brushed brass"],
            ["brown wood", "green plants", "beige", "warm orange", "rustic materials"],
        ),
        (
            "Coastal Airy",
            "A breezy, light-filled coastal bedroom in ocean blue, crisp white, and sandy linen.",
            "white upholstered platform bed, ocean blue linen headboard, crisp white walls, sandy beige jute rug, white-painted nightstands, rattan pendant lamp, sheer white curtains, driftwood art",
            ["ocean blue", "crisp white", "sandy beige"],
            ["dark colors", "brown wood", "black metal", "warm orange", "terracotta", "heavy fabrics"],
        ),
        (
            "Bold Cobalt Art Deco",
            "Dramatic high-contrast bedroom with cobalt blue, black, and polished brass geometric flair.",
            "sculptural cobalt blue velvet bed with fan headboard, black fluted wood accent wall, polished brass orb chandelier, geometric gold-and-navy rug, bold velvet accent chair in cobalt",
            ["cobalt blue", "matte black", "polished brass"],
            ["brown wood", "green plants", "beige", "warm orange", "terracotta", "rustic textures"],
        ),
        (
            "Colorful Maximalist",
            "High-energy bedroom with mustard yellow walls, a terracotta sofa, and saturated jewel-tone patterns.",
            "mustard yellow accent wall, terracotta velvet headboard, geometric kilim rug in mustard and deep teal, sculptural Memphis-style nightstands, oversized colorful abstract art, teal velvet armchair",
            ["mustard yellow", "terracotta orange", "deep teal"],
            ["grey", "beige", "neutral", "white walls", "brown wood", "minimal decor"],
        ),
    ]

    _LIVING_CONCEPTS = [
        (
            "Modern Contemporary",
            "A clean charcoal-and-white living room with a curved boucle sofa, travertine coffee table, and arc floor lamp.",
            "curved light-grey boucle sectional sofa, round travertine stone coffee table, white walls, minimalist oak TV media console, large neutral textured rug, brushed steel arc floor lamp, abstract canvas art",
            ["light grey", "travertine white", "oak natural"],
            ["brown wood", "green plants", "warm orange", "terracotta", "gold ornate"],
        ),
        (
            "Japandi Calm",
            "Serene Japanese-Scandinavian living room — warm taupe, pale wood, matte black accents, paper lighting.",
            "low-profile pale oak frame sofa with warm taupe linen cushions, paper Akari floor lamp, low round cedar tea table, tatami-inspired neutral jute rug, minimal stoneware decor, matte black shelf brackets",
            ["warm taupe", "pale oak", "matte black"],
            ["green plants", "bright colors", "ornate patterns", "gold", "warm brown wood", "beige-cream"],
        ),
        (
            "Industrial Warehouse",
            "Edgy metropolitan loft living room — charcoal walls, black metal, cognac leather, exposed Edison lighting.",
            "distressed cognac leather Chesterfield sofa, reclaimed wood and black iron coffee table, charcoal concrete-effect accent wall, black metal open shelving, industrial pulley pendant lights, dark geometric rug",
            ["charcoal grey", "black iron", "cognac leather"],
            ["pastel colors", "floral decor", "warm beige", "white furniture", "green plants"],
        ),
        (
            "High Luxury Penthouse",
            "Opulent high-end living room in deep navy — velvet sofa, black marble coffee table, brass chandelier.",
            "tufted royal navy velvet sofa, Nero Marquina black marble coffee table, brushed gold chandelier, high-pile silk rug in champagne, brass side tables, tailored emerald velvet armchairs, deep navy walls",
            ["deep navy blue", "black marble", "brushed brass"],
            ["brown wood", "green plants", "beige", "white walls", "warm orange", "rustic"],
        ),
        (
            "Coastal Airy",
            "A breezy blue-and-white coastal living room with rattan, linen, and bright natural light.",
            "white linen slipcovered sofa, ocean blue throw cushions, light rattan armchair, driftwood and glass coffee table, sisal rug, white shiplap walls, rattan pendant, large shell-and-blue artwork",
            ["ocean blue", "crisp white", "sandy beige"],
            ["dark colors", "black metal", "brown wood", "warm orange", "heavy velvet", "ornate gold"],
        ),
        (
            "Bold Colorful Studio",
            "High-energy artistic living room — mustard yellow sofa, cobalt blue walls, black-and-white geometric rug.",
            "mustard yellow velvet sofa, cobalt blue walls, geometric black-and-white area rug, sculptural Memphis-style accent chair in terracotta, oversized colorful modern art, brass and smoked glass coffee table",
            ["cobalt blue", "mustard yellow", "terracotta"],
            ["grey", "beige", "neutral walls", "brown wood", "green plants", "minimal decor"],
        ),
        (
            "Modern Monochrome Elegance",
            "All-white or all-sage living room — one dominant color, clean geometry, linen and lacquer only.",
            "all-white linen tuxedo sofa, sage green lacquer accent wall, white oak media console, ivory shearling armchair, geometric white ceramic lamps, white-painted floorboards, minimal monochrome art",
            ["sage green", "all white", "ivory"],
            ["brown wood", "terracotta", "gold ornate", "busy patterns", "dark colors", "warm orange"],
        ),
    ]

    _STUDY_CONCEPTS = [
        (
            "Modern Workspace",
            "A charcoal-and-white study with a floating desk, mesh chair and linear LED task lighting.",
            "floating white lacquer desk, charcoal mesh ergonomic chair, black metal open bookshelf, linear LED desk lamp, ivory walls, geometric grey rug",
            ["charcoal grey", "white lacquer", "black metal"],
            ["brown wood", "green plants", "beige", "warm oak"],
        ),
        (
            "Japandi Quiet Desk",
            "Low pale-ash writing desk, linen chair, paper lantern, uncluttered surfaces.",
            "low pale ash writing desk, linen slipcovered chair, paper Akari lamp, stoneware tray, warm taupe walls, no clutter",
            ["warm taupe", "pale ash", "matte black"],
            ["green plants", "brown wood", "gold", "busy patterns"],
        ),
        (
            "Industrial Studio",
            "Black pipe desk, cognac leather chair, Edison lamp, concrete-look wall.",
            "black steel pipe desk, cognac leather office chair, Edison desk lamp, metal grid shelving, charcoal concrete wall",
            ["charcoal grey", "black iron", "cognac leather"],
            ["pastel", "beige", "green plants", "whitewashed wood"],
        ),
        (
            "Opulent Library Study",
            "Navy built-in look, brass lamp, emerald velvet chair, marble desktop.",
            "deep navy walls, brass architect lamp, emerald velvet chair, marble-top desk, gold hardware, ivory rug",
            ["deep navy", "brushed brass", "emerald velvet"],
            ["brown wood", "beige", "green plants", "rustic"],
        ),
        (
            "Coastal Bright Office",
            "White desk, ocean-blue chair, rattan shelf, bright daylight.",
            "white painted desk, ocean blue upholstered chair, rattan bookshelf, sisal rug, sheer curtains, driftwood tray",
            ["ocean blue", "crisp white", "sandy beige"],
            ["dark colors", "brown wood", "black metal", "terracotta"],
        ),
        (
            "Bold Cobalt Studio",
            "Cobalt desk, mustard chair, black geometric rug, graphic art.",
            "cobalt blue lacquer desk, mustard velvet chair, black-and-white geometric rug, Memphis lamp, oversized colour-block art",
            ["cobalt blue", "mustard yellow", "matte black"],
            ["brown wood", "beige", "green plants", "neutral grey"],
        ),
        (
            "Sage Monochrome Atelier",
            "All-sage and ivory study, lacquer desk, linen chair, hidden LED.",
            "sage green lacquer desk, ivory linen chair, white oak slim shelf, hidden linear LED, monochrome ceramic objects",
            ["sage green", "ivory", "white oak"],
            ["brown wood", "terracotta", "gold ornate", "dark navy"],
        ),
    ]

    @classmethod
    def _fallback_concepts(cls, room_type: str, user_style: str = "Modern"):
        room = (room_type or "").lower()
        if any(k in room for k in ("balcony", "terrace", "patio", "deck", "veranda")):
            return cls._BALCONY_CONCEPTS
        if any(k in room for k in ("bedroom", "guest room", "master", "kids room", "nursery")):
            return cls._BEDROOM_CONCEPTS
        if any(k in room for k in ("study", "office", "workspace")):
            return cls._STUDY_CONCEPTS
        return cls._LIVING_CONCEPTS

