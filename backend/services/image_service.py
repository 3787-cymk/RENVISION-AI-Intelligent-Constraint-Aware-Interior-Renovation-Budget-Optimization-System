import json
import re
from providers.image_edit_provider import ImageEditProvider, ImageEditError
from services.analysis_utils import summarize_architecture, summarize_interior


def _style_key(style: str) -> str:
    """Match a free-form style string like 'Modern Minimal' or 'Luxury Contemporary'
    against our known personality keywords, preferring the most specific/first match."""
    s = (style or "").strip().lower()
    for key in STYLE_PERSONALITY:
        if key != "default" and key in s:
            return key
    return "default"


# Each supported aesthetic gets its own real personality — specific palettes, materials,
# and furniture language — instead of every style collapsing into the same generic
# "modern refresh" the image model defaults to when given only a style name.
STYLE_PERSONALITY = {
    "luxury": (
        "STYLE PERSONALITY — {style}: rich, opulent, high-end materials — think marble or "
        "quartz surfaces, brushed brass or gold fixtures, velvet or leather upholstery, deep "
        "jewel tones (emerald, navy, burgundy) or warm neutrals with metallic accents, "
        "statement lighting (chandeliers, sculptural lamps), tailored/upholstered furniture "
        "with clean structured silhouettes. Feels expensive and considered, never gaudy."
    ),
    "modern": (
        "STYLE PERSONALITY — {style}: clean geometric lines, a restrained neutral-plus-one-accent "
        "palette (charcoal, white, warm wood, one bold accent colour), matte and glossy material "
        "contrast, low-profile furniture, integrated/hidden storage, statement lighting fixtures "
        "as focal points, uncluttered surfaces."
    ),
    "minimal": (
        "STYLE PERSONALITY — {style}: pared-back palette (whites, warm greys, one natural wood "
        "tone), only essential furniture pieces, generous negative space, hidden storage, simple "
        "unadorned window treatments, quiet textures (linen, matte finishes) — every remaining "
        "object should feel intentional, nothing decorative for its own sake."
    ),
    "scandinavian": (
        "STYLE PERSONALITY — {style}: light woods (oak, ash, birch), soft whites and warm "
        "off-whites, cosy natural textiles (wool throws, woven rugs), functional simple-lined "
        "furniture, plants, abundant soft natural-feeling light, pale muted accent colours "
        "(dusty blue, sage) — hygge, warm-minimal, never stark or cold."
    ),
    "industrial": (
        "STYLE PERSONALITY — {style}: exposed materials (brick-look or concrete-look walls, "
        "black metal frames), raw wood tones, leather, dark neutral palette with warm metal "
        "accents (black iron, aged brass), Edison-style or exposed-bulb lighting, utilitarian "
        "furniture silhouettes with visible structure/joinery."
    ),
    "bohemian": (
        "STYLE PERSONALITY — {style}: layered warm earthy tones (terracotta, rust, mustard, "
        "deep green), mixed natural textures (rattan, jute, macrame, woven textiles), varied "
        "patterns used cohesively, abundant plants, warm ambient lighting, an eclectic but "
        "curated mix of furniture rather than a matched set."
    ),
    "traditional": (
        "STYLE PERSONALITY — {style}: classic symmetrical furniture silhouettes, warm rich "
        "wood tones, refined fabrics, layered warm lighting, a cohesive warm neutral or muted "
        "jewel-tone palette, tasteful classic patterns/mouldings — timeless and elegant, not "
        "dated or fussy."
    ),
    "coastal": (
        "STYLE PERSONALITY — {style}: light airy palette (whites, sandy neutrals, soft ocean "
        "blues), natural woven textures (rattan, jute, linen), light woods, abundant natural "
        "light, relaxed casual furniture silhouettes — breezy and fresh, never dark or heavy."
    ),
    "japandi": (
        "STYLE PERSONALITY — {style}: Japanese-Scandinavian fusion — pale natural wood, "
        "low-profile furniture close to the floor, warm beige and stone neutrals, paper or "
        "linen-shade lighting, minimal ornament, a few deliberate natural elements (a single "
        "plant, a ceramic vessel) — calm, uncluttered, quietly warm rather than stark."
    ),
    "maximalist": (
        "STYLE PERSONALITY — {style}: bold saturated colour combinations, layered patterns "
        "(florals, geometrics, stripes) used together confidently, a mix of rich jewel tones "
        "and warm brights, statement furniture silhouettes, gallery-style layered artwork, "
        "varied textures and lighting layers — abundant and characterful, never sparse or shy."
    ),
    "default": (
        "STYLE PERSONALITY — {style}: choose a specific, cohesive colour palette and material "
        "language that clearly matches this style's real-world design conventions rather than "
        "defaulting to a generic neutral grey/white scheme."
    ),
}
# Idea #1 honours the user's actual chosen Design Aesthetic. Every idea after that
# rotates to a DIFFERENT style family entirely -- when every idea stayed within one
# style family, all 7 concepts converged on the same palette/materials (e.g.
# "Traditional" produced 7 variations of the same brown-wood antique study, since
# they all shared the identical STYLE PERSONALITY text).
_PERSONALITY_ROTATION = ["luxury", "modern", "minimal", "scandinavian", "industrial", "bohemian", "traditional", "coastal", "japandi", "maximalist"]

# Previously balconies always got ONE static sentence suggesting "hanging swing
# chair or compact outdoor sofa" -- every idea gravitated toward the same
# combination regardless of how different its title/style was meant to be.
# Rotate through genuinely different layout approaches per idea instead.
_BALCONY_APPROACHES = [
    "a cozy lounge corner with a compact 2-seater outdoor sofa or loveseat, a low coffee table, and a floor lamp",
    "a built-in or modular bench with hidden under-seat storage, topped with weatherproof cushions, plus a slim side table",
    "a two-person outdoor dining/bistro nook with a small round table and two chairs, ideal for morning coffee",
    "a single-chair reading or meditation corner with one statement accent chair, a small side table, and a floor cushion",
    "a vertical-garden-led space: tiered or wall-mounted planters as the visual anchor, with minimal low-profile seating (a stool or bench) tucked below",
    "a hammock or hanging-chair relaxation spot paired with a small drinks table and layered floor textiles",
    "a multi-zone layout combining a narrow bench with storage along one railing and a slim console or plant shelf along the other",
]


class ImageService:
    @classmethod
    def build_edit_instruction(
        cls,
        analysis: dict,
        style: str,
        plan_items: list,
        idea: dict | None = None,
        constraints: dict | None = None,
        idea_index: int = 0,
    ) -> str:
        constraints = constraints or {}
        plan_items = plan_items or []
        added = [item["name"] for item in plan_items if item.get("tier") not in ["kept", "none"]]
        kept = [item["name"] for item in plan_items if item.get("tier") == "kept"]
        removed = [item["name"] for item in plan_items if item.get("tier") == "none"]
        adds = constraints.get("adds") or []
        idea_specific_changes = constraints.get("idea_specific_changes") or ""
        idea_direction = constraints.get("idea_direction") or ""
        room_type = (analysis or {}).get("room_type") or "this interior space"
        # A room is "sparse" (needs furnishing, not just restyling) when it has NO existing
        # furniture/fixtures/decor detected — e.g. an empty balcony. This is authoritative and
        # is emitted explicitly below, because the renderer's tier-based guess is wrong here:
        # a kept flooring/wall surface would otherwise mask a genuinely empty room.
        _actionable = (analysis or {}).get("actionable_objects") or []
        _furniture_count = sum(1 for o in _actionable if o.get("group") in ("furniture", "fixtures", "decor"))
        is_sparse_room = _furniture_count == 0
        # Doors/windows/openings specifically -- not full walls/ceiling/floor, whose
        # bounding boxes are usually huge background regions that would block almost
        # all furniture editing if protected the same way. This is what lets the local
        # renderer hard-guarantee a door can't be hallucinated away: it protects the
        # exact pixels after generation, regardless of what the model does elsewhere.
        protect_types = ("door", "window", "opening")
        protect_names = {
            str(o.get("name")) for o in (analysis.get("locked_objects") or [])
            if any(t in str(o.get("type", "")).lower() for t in protect_types)
        }
        locked_boxes = [
            {"x": sm.get("x"), "y": sm.get("y"), "w": sm.get("w"), "h": sm.get("h")}
            for sm in (analysis.get("spatial_map") or [])
            if sm.get("name") in protect_names
        ]
        room_type_key = str(room_type).lower().strip()
        if room_type_key in ("balcony", "terrace"):
            approach = _BALCONY_APPROACHES[idea_index % len(_BALCONY_APPROACHES)]
            room_redesign_rules = (
                f"MUST visibly furnish this {room_type_key} as a complete outdoor living space "
                f"using THIS specific approach: {approach}. Add appropriate greenery (planters, "
                f"hanging plants, or a vertical garden), a floor treatment (outdoor rug, decking, "
                f"or artificial grass), and decorative lighting suited to the mood. Use the "
                f"existing open floor area efficiently. The renovation must be about furniture, "
                f"layout and lifestyle use, NOT about changing doors, windows or railings."
            )
        else:
            room_redesign_rules = {
                "bedroom": "MUST visibly redesign this BEDROOM. Change the bed, nightstands, rug and lighting. NEVER add a sofa, living room, dining table or office desk — this is a BEDROOM only.",
                "living_room": "MUST visibly redesign this LIVING ROOM. Change sofa, coffee table, rug, TV unit and lighting. NEVER add a bed, desk or dining table — this is a LIVING ROOM only.",
                "living": "MUST visibly redesign this LIVING ROOM. Change sofa, coffee table, rug, TV unit and lighting. NEVER add a bed, desk or dining table — this is a LIVING ROOM only.",
                "study": "MUST visibly redesign this STUDY/HOME OFFICE. Show a desk, ergonomic chair, shelving and desk lamp. ABSOLUTELY NO SOFA, NO COUCH, NO BED, NO DINING TABLE — this is a STUDY/OFFICE workspace only. Every concept must still have a desk and chair.",
                "office": "MUST visibly redesign this OFFICE WORKSPACE. Show a desk, office chair, shelving and task lighting. ABSOLUTELY NO SOFA, NO COUCH, NO BED — this is an OFFICE only. Every concept must still have a desk and chair.",
                "dining_room": "MUST visibly redesign this DINING ROOM. Change dining table, chairs, pendant light and sideboard. NEVER add a sofa, bed or office desk — this is a DINING ROOM only.",
                "dining": "MUST visibly redesign this DINING ROOM. Change dining table, chairs, pendant light and sideboard. NEVER add a sofa, bed or office desk — this is a DINING ROOM only.",
                "hallway": "MUST visibly redesign this HALLWAY. Add console, mirror, runner rug and wall lighting. NEVER add furniture for a different room type.",
            }.get(room_type_key, "MUST make substantial visible physical furniture and decor changes appropriate to this exact room. Prioritize furniture replacement, new furniture, materials, colours and arrangement over simple lighting or colour changes.")
        idea_block = ""
        color_mandate_block = ""
        lighting_marker = ""
        furniture_marker = ""
        idea_personality = ""
        if idea:
            palette = idea.get("palette") or []
            avoid = idea.get("avoid") or []
            palette_str = " + ".join(palette) if palette else ""
            avoid_str = ", ".join(avoid) if avoid else ""
            lighting_kw = idea.get("lighting") or ""
            furniture_kw = idea.get("furniture") or idea.get("style_keywords") or ""
            lighting_marker = f"LIGHTING_MARKER: {lighting_kw}" if lighting_kw else ""
            furniture_marker = f"FURNITURE_MARKER: {furniture_kw}" if furniture_kw else ""
            color_mandate_block = f"""
COLOR MANDATE — ABSOLUTE HIGHEST PRIORITY — OVERRIDES ALL DEFAULTS:
Dominant palette: {palette_str or idea.get('style_keywords', '')[:80]}
DO NOT USE any of these in this concept: {avoid_str or "brown wood, warm beige, green plants"}
COLOR_PALETTE_MARKER: {palette_str}
COLOR_AVOID_MARKER: {avoid_str or "brown wood, warm beige, green plants"}
{lighting_marker}
{furniture_marker}
Every visible surface — walls, floor finish, upholstery, rug, curtains, cushions, cabinetry — MUST
use the dominant palette above. Do NOT fall back to brown, beige, or warm wood tones unless they
are explicitly listed in the palette above. If the source image has these colors, they must be
REPLACED by the palette colors listed above.
"""
            idea_block = f"""
DESIGN DIRECTION FOR THIS VARIATION — this must look visibly, distinctly different from the
other renovation options for this same room. Commit fully to this specific palette and material
language rather than a generic "modern" refresh:
Title: {idea.get('title')}
Direction: {idea.get('direction')}
Concrete materials/colours/finishes to use: {idea.get('style_keywords')}
IMPORTANT REAL REDESIGN: Make at least 3 clearly visible physical design changes. Replace major furniture with visibly different silhouettes, shapes, upholstery or materials when CHANGE items are present. Actually add every ADD item. Use the idea-specific furniture and material choices, not just its colours. Where possible, rearrange movable furniture while preserving room geometry and camera. A result that only changes wall colour, lighting, cushions or small decor is NOT acceptable. Apply these specific materials and colours to the walls, flooring, textiles and furniture finishes
listed under CHANGE/ADD below — don't default to a neutral palette if the direction calls for bold
colour or distinct material choices.
If this room has no plain paintable wall (e.g. it's covered by built-in shelving, wood panelling,
or windows), apply this variation's colour/material identity to whatever surfaces ARE changeable
instead — the shelving/cabinetry finish, desk/table material, chair and cushion upholstery, rug,
curtains, and any wall-mounted decor. Every one of the room's renovation options must still be
clearly distinguishable from the others at a glance, even without a plain wall to repaint.
Do not vary architecture, camera, windows, doors, or room type.
"""
            idea_personality = (
                f"STYLE PERSONALITY — {idea.get('title') or style}: "
                f"commit to palette {palette_str or idea.get('style_keywords', '')}; "
                f"furniture {furniture_kw or 'distinct silhouettes for this concept'}; "
                f"lighting {lighting_kw or 'concept-specific lighting'}. "
                f"Do not use {avoid_str or 'brown wood, beige, generic green plants'}."
            )

        # When a concept is provided, ITS palette/furniture/lighting is the personality.
        # Rotating a generic STYLE_PERSONALITY (Luxury vs Coastal vs Industrial) on top of
        # that used to fight the concept and collapse many renders toward the same brown/
        # beige/warm-wood look.
        if idea_personality:
            style_personality = idea_personality
        else:
            anchor_key = _style_key(style)
            if idea_index == 0:
                personality_key, personality_label = anchor_key, style
            else:
                rotation_pool = [k for k in _PERSONALITY_ROTATION if k != anchor_key] or _PERSONALITY_ROTATION
                personality_key = rotation_pool[(idea_index - 1) % len(rotation_pool)]
                personality_label = personality_key.capitalize()
            style_personality = STYLE_PERSONALITY.get(personality_key, STYLE_PERSONALITY["default"]).format(style=personality_label)

        design_notes = (constraints.get("design_notes") or "").strip()
        # Build the adds summary for the prompt — so "add black rug" appears explicitly
        adds_list = [
            (a.get("name") if isinstance(a, dict) else str(a))
            for a in (constraints.get("adds") or [])
            if (a.get("name") if isinstance(a, dict) else a)
        ]
        adds_summary = (", ".join(adds_list[:5])) if adds_list else ""

        # Concept-specific visual identity: wall colour + key furniture injected into
        # the USER OVERRIDE block so they appear at token position 1-2 in the SDXL prompt.
        # This is what makes each concept visually different — not just a palette swap.
        concept_changes = []
        if idea and not design_notes:
            palette_words = (idea.get("palette") or [])
            # Wall colour — the single most impactful visual change
            if palette_words:
                wall_col = str(palette_words[0]).strip()
                concept_changes.append(f"paint walls {wall_col}")
            # Primary furniture piece from concept
            furniture_kw = (idea.get("furniture") or idea.get("style_keywords") or "")
            if furniture_kw:
                first_piece = re.split(r'[,;]', furniture_kw)[0].strip()[:50]
                if first_piece:
                    concept_changes.append(first_piece)

        # USER OVERRIDE block: user changes + adds + concept identity → token 1 in prompt
        override_parts = []
        if design_notes:
            override_parts.append(design_notes)
        if adds_summary:
            override_parts.append(f"ADD: {adds_summary}")
        if concept_changes:
            override_parts.extend(concept_changes)
        full_override = " | ".join(override_parts)
        design_notes_block = f"""
USER OVERRIDE — MANDATORY, TAKES PRIORITY OVER ANYTHING ELSE IN THIS PLAN INCLUDING KEEP ITEMS:
{full_override}
""" if full_override else ""

        return f"""
{color_mandate_block}
ROOM-SPECIFIC RENOVATION REQUIREMENT — MANDATORY
{room_redesign_rules}
{design_notes_block}

The renovation must visibly change the interior design of this exact room. Preserve the architectural shell and camera, but use the available space to create a substantially different furniture, material, colour and decor composition. For sparse or empty rooms, furnishing the space is the renovation — do not waste the edit primarily on doors, windows or minor surface changes.

EDIT THE PROVIDED IMAGE. Do not generate a different room. This is an in-place photo edit of the EXACT room in the attached photo.

HARD CONSTRAINTS (never violate these):
1. Keep the same room type, camera angle, perspective and framing as the source photo.
2. Keep the walls, windows, doors, ceiling and floor geometry exactly where they are.
3. Do not invent furniture, architecture, or objects that are not implied by the renovation plan below.
4. Items under KEEP remain the same PHYSICAL PIECE of furniture (don't remove or replace it) — but its colour, fabric or finish MAY be updated to fit this idea's palette if that palette calls for it. Only the architectural shell (walls, windows, doors, ceiling, floor) must look pixel-identical to the source photo; furniture colours and materials are fair game for a cohesive new look.
5. Items listed under "action": "add" in the RENOVATION PLAN below are NEW furniture/decor that
   do not exist in the source photo yet — actually place them into empty/open floor space in the
   room, sized and positioned realistically. Do not skip these just because they weren't in the
   original photo — adding them IS the renovation for a sparsely furnished room.

QUALITY BAR — this must read as a professional interior-design portfolio "after" photo, not a
rough edit:
- Photorealistic, sharp, well-exposed, magazine/portfolio quality — the kind of image a real
  interior designer would put in their portfolio to win new clients.
- The result must look BETTER than the original photo in every case — never messier, blander,
  emptier, lower-resolution, or more awkward than the source. If in doubt, make a smaller,
  cleaner change rather than a large but sloppy one.
- Realistic furniture proportions and placement — nothing floating, overlapping, warped, or
  physically implausible. Furniture should sit correctly on the floor and against walls.
- Lighting should look natural and intentional for a {room_type}: balanced exposure, soft
  shadows, warm inviting light where appropriate — avoid flat, harsh, or blown-out lighting.
- Colours and materials should work together as a coherent, professionally curated palette —
  not a random assortment of unrelated tones.
- Avoid visual clutter: the room should feel considered and functional, appropriate for a
  {room_type}, not sparse/empty or overstuffed.

{style_personality}

This palette applies to EVERY visible surface and furniture piece, including items marked
KEEP — their physical form/silhouette stays the same, but their colour and finish must
match THIS idea's palette, not the original photo's colours.

Edit the provided image and renovate this exact room.

SPARSE_ROOM_FURNISH: {"yes" if is_sparse_room else "no"}

ORIGINAL ROOM ANALYSIS
- Detected Room Type: {room_type}
- Current Style: {analysis.get("current_style", "Traditional")}
- Dimensions: {analysis.get("dimensions", "unknown")}
- Storage Rating: {analysis.get("storage_rating", "Low")}
- Lighting Rating: {analysis.get("lighting_rating", "Moderate")}
- Spatial Facts: {json.dumps(analysis.get("spatial_relationships") or [])}

DETECTED OBJECTS
- Architecture (Locked): {json.dumps(analysis.get("locked_objects") or [])}
- Replaceable/Actionable: {json.dumps(analysis.get("actionable_objects") or [])}
LOCKED ARCHITECTURE REGIONS (percentage image coordinates x/y/width/height — do not alter pixels in these regions)
{json.dumps(locked_boxes)}

USER CONSTRAINTS
- Style Target: {style}
- Budget: {constraints.get("budget", 50000.0)}
- Keeps: {json.dumps(constraints.get('keeps') or kept)}
- Changes: {json.dumps(constraints.get('changes') or added)}
- Removes: {json.dumps(constraints.get('removes') or removed)}
- Additions: {json.dumps(adds)}

RENOVATION PLAN TO APPLY
{json.dumps([{k: item.get(k) for k in ('name', 'category', 'tier', 'cost', 'description', 'reason')} for item in plan_items], indent=2)}

{idea_block}

IDEA-SPECIFIC PHYSICAL REDESIGN — MANDATORY
Design direction: {idea_direction}
Required physical changes: {idea_specific_changes}
Use these instructions specifically for THIS variation. Make the furniture choices, arrangement, materials and overall design visibly different from the other variations. Do not create a variation that only changes colours or lighting.

Remember: Edit only the interior furniture, colors, lighting, and finishes. Do not modify the room structure, walls, windows, doors, camera viewpoint, or perspective.
"""


    @classmethod
    async def generate_design(
        cls,
        original_image_url: str,
        room_type: str,
        style: str,
        plan_items: list,
        tier: str = "recommended",
        image_bytes: bytes | None = None,
        image_mime: str | None = None,
        analysis: dict | None = None,
        idea: dict | None = None,
        constraints: dict | None = None,
        idea_index: int = 0,
    ) -> str:
        if not image_bytes:
            raise ImageEditError(
                "The original uploaded photo could not be read, so the room cannot be renovated in-place."
            )
        instruction = cls.build_edit_instruction(
            analysis or {"room_type": room_type},
            style,
            plan_items,
            idea=idea,
            constraints=constraints,
            idea_index=idea_index,
        )
        print(f"Image-edit instruction ({(idea or {}).get('title') or tier}): {instruction[:500]}...")
        return await ImageEditProvider.edit_image(image_bytes, image_mime or "image/jpeg", instruction)