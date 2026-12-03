"""
Preset renovation concepts for Study Room and Kitchen.

These 14 images are served from /preset/<n>.png (Vite public folder).
All other room types continue to use the dynamic AI generation pipeline.

Mapping:
  Study Room  → images 1–7   (study_concepts)
  Kitchen     → images 8–14  (kitchen_concepts)
"""

# Room-type slugs that activate preset mode.
# Matching is case-insensitive and substring-based (see is_preset_room).
PRESET_ROOM_TYPES = {
    "study": "study",
    "office": "study",        # office/study treated identically
    "workspace": "study",
    "kitchen": "kitchen",
}

# Titles for each concept — shown in the UI cards.
_STUDY_TITLES = [
    "Contemporary Study",
    "Japandi Workspace",
    "Industrial Atelier",
    "Luxe Library Study",
    "Coastal Bright Office",
    "Bold Cobalt Studio",
    "Sage Monochrome Desk",
]

_KITCHEN_TITLES = [
    "Modern Farmhouse Kitchen",
    "Sleek Handleless Kitchen",
    "Industrial Open Kitchen",
    "Warm Oak & Marble Kitchen",
    "Classic White Shaker Kitchen",
    "Bold Navy & Brass Kitchen",
    "Scandinavian Light Kitchen",
]

_STUDY_KW = [
    "charcoal desk, mesh chair, black shelf, LED lamp",
    "pale ash desk, linen chair, paper lantern",
    "black pipe desk, cognac leather chair, Edison lamp",
    "navy walls, brass lamp, emerald velvet chair",
    "white desk, ocean blue chair, rattan shelf",
    "cobalt lacquer desk, mustard chair, geometric rug",
    "sage lacquer desk, ivory linen chair, LED strip",
]

_KITCHEN_KW = [
    "shaker cabinets, farmhouse sink, open shelves",
    "handleless gloss cabinets, quartz counter, island",
    "exposed brick, open shelves, black fixtures",
    "warm oak cabinets, marble counter, brass pulls",
    "white shaker, subway tile, chrome fixtures",
    "navy cabinets, brass hardware, marble backsplash",
    "light birch cabinets, white walls, minimal decor",
]


def _make_concepts(image_numbers: list[int], titles: list[str], keywords: list[str]) -> list[dict]:
    """Build idea dicts in the same shape the generate-ideas endpoint returns."""
    # Give each preset concept realistic-looking scores so VersionHistory and
    # comparison show useful data instead of all zeros.
    _base_scores = [
        {"overall": 7.8, "aesthetics": 8.0, "functionality": 7.5, "budget_efficiency": 6.5, "storage_improvement": "+12%"},
        {"overall": 8.1, "aesthetics": 8.5, "functionality": 7.8, "budget_efficiency": 6.0, "storage_improvement": "+18%"},
        {"overall": 7.5, "aesthetics": 7.8, "functionality": 7.2, "budget_efficiency": 7.0, "storage_improvement": "+8%"},
        {"overall": 8.4, "aesthetics": 9.0, "functionality": 7.8, "budget_efficiency": 5.5, "storage_improvement": "+15%"},
        {"overall": 7.9, "aesthetics": 8.2, "functionality": 7.6, "budget_efficiency": 7.2, "storage_improvement": "+20%"},
        {"overall": 8.0, "aesthetics": 8.4, "functionality": 7.7, "budget_efficiency": 6.8, "storage_improvement": "+10%"},
        {"overall": 7.7, "aesthetics": 8.1, "functionality": 7.4, "budget_efficiency": 7.5, "storage_improvement": "+14%"},
    ]
    _base_costs = [42000, 48000, 38000, 65000, 45000, 52000, 35000]
    concepts = []
    for i, (num, title, kw) in enumerate(zip(image_numbers, titles, keywords)):
        img_path = f"/preset/{num}.png"
        sc = _base_scores[i % len(_base_scores)]
        cost = _base_costs[i % len(_base_costs)]
        concepts.append({
            "id": f"preset_{num}",
            "title": title,
            "direction": title,
            "style_keywords": kw,
            "image_url": img_path,
            "version_number": i + 1,
            "cost": cost,
            "plan": [],
            "scores": sc,
        })
    return concepts


STUDY_CONCEPTS: list[dict] = _make_concepts(
    list(range(1, 8)), _STUDY_TITLES, _STUDY_KW
)

KITCHEN_CONCEPTS: list[dict] = _make_concepts(
    list(range(8, 15)), _KITCHEN_TITLES, _KITCHEN_KW
)


def is_preset_room(room_type: str) -> bool:
    """Return True if this room type should use preset images."""
    rt = (room_type or "").strip().lower()
    return any(key in rt for key in PRESET_ROOM_TYPES)


def get_preset_concepts(room_type: str) -> list[dict] | None:
    """
    Return the preset concept list for study/kitchen, or None for all other rooms.
    Caller must check for None and fall through to the AI generation pipeline.
    """
    rt = (room_type or "").strip().lower()
    if any(k in rt for k in ("study", "office", "workspace")):
        return STUDY_CONCEPTS
    if "kitchen" in rt:
        return KITCHEN_CONCEPTS
    return None
