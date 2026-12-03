import csv
import os
from functools import lru_cache

CATALOG_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "furniture_catalog.csv")

# Maps the wide variety of slugs the vision model can produce (e.g. "office_chair",
# "study_desk", "reading_lamp", "accent_wall") onto the small set of categories the
# catalog actually has real pricing/tier data for. Checked in order — first match wins.
CATEGORY_ALIASES = [
    ("bed", ("bed", "daybed", "bunk")),
    ("wardrobe", ("wardrobe", "closet", "almirah", "armoire")),
    ("sofa", ("sofa", "couch", "sectional", "loveseat")),
    ("armchair", ("armchair", "accent_chair", "lounge_chair", "recliner")),
    ("dining_table", ("dining_table", "dining", "kitchen_table")),
    ("office_desk", ("desk", "workstation", "study_table")),
    ("chair", ("chair", "stool", "seat")),
    ("tv_console", ("tv_console", "tv_stand", "media_unit", "entertainment_unit")),
    ("wall_paint", ("wall_paint", "wall_color", "wallpaper", "wall_finish", "accent_wall")),
    ("flooring", ("flooring", "floor_tile", "carpet_floor", "floor_finish")),
    ("ceiling_light", ("ceiling_light", "light_fixture", "chandelier", "pendant_light", "lamp")),
    ("curtains", ("curtain", "drape", "blind", "window_treatment")),
]

STYLE_ALIASES = {
    "modern minimal": "modern", "contemporary": "modern", "mid century": "modern",
    "luxury": "luxury", "opulent": "luxury", "glam": "luxury",
    "minimal": "minimal", "minimalist": "minimal",
    "scandinavian": "scandinavian", "hygge": "scandinavian", "nordic": "scandinavian",
    "industrial": "industrial", "loft": "industrial",
    "bohemian": "bohemian", "boho": "bohemian", "eclectic": "bohemian",
    "traditional": "traditional", "classic": "traditional",
    "coastal": "coastal", "beach": "coastal",
}


@lru_cache(maxsize=1)
def _load_catalog() -> list[dict]:
    if not os.path.exists(CATALOG_PATH):
        return []
    with open(CATALOG_PATH, newline="") as f:
        return list(csv.DictReader(f))


def _canonical_category(slug: str) -> str | None:
    s = (slug or "").lower()
    for canonical, aliases in CATEGORY_ALIASES:
        if any(alias in s for alias in aliases):
            return canonical
    return None


def _canonical_style(style: str) -> str:
    s = (style or "").lower()
    # Prefer whichever alias phrase the input actually STARTS WITH (the primary style
    # word), picking the longest such match — this avoids a shorter, unrelated alias
    # elsewhere in the string winning by accident (e.g. "Luxury Contemporary" contains
    # both "luxury" and "contemporary"; the leading word is the one that should win).
    prefix_matches = [(phrase, canonical) for phrase, canonical in STYLE_ALIASES.items() if s.startswith(phrase)]
    if prefix_matches:
        phrase, canonical = max(prefix_matches, key=lambda pair: len(pair[0]))
        return canonical
    # Fall back to a plain substring search (e.g. "Warm Minimal" doesn't start with
    # "minimal", but should still resolve to it).
    substring_matches = [(phrase, canonical) for phrase, canonical in STYLE_ALIASES.items() if phrase in s]
    if substring_matches:
        phrase, canonical = max(substring_matches, key=lambda pair: len(pair[0]))
        return canonical
    return "modern"


class CatalogService:
    """Looks up real, priced catalog tiers for a detected object + target style,
    instead of relying on formulaic seeded-random placeholder pricing."""

    @classmethod
    def tiers_for(cls, category_slug: str, style: str) -> list[dict] | None:
        canonical_category = _canonical_category(category_slug)
        if not canonical_category:
            return None
        canonical_style = _canonical_style(style)
        rows = _load_catalog()
        matches = [
            r for r in rows
            if r["category"] == canonical_category and r["style"] == canonical_style
        ]
        if not matches:
            return None
        order = {"budget": 0, "recommended": 1, "dream": 2}
        matches.sort(key=lambda r: order.get(r["tier"], 99))
        return [
            {
                "tier": r["tier"],
                "name": r["name"],
                "cost": int(r["price_inr"]),
                "aesthetics": int(r["aesthetics"]),
                "storage": int(r["storage"]),
                "functionality": int(r["functionality"]),
                "description": r["description"],
            }
            for r in matches
        ]

    @classmethod
    def sample_for_prompt(cls, category_slugs: list[str], style: str, limit: int = 6) -> list[dict]:
        """A small grounding sample to hand to the LLM planner so its proposed item
        names/prices are anchored to something real instead of invented from scratch."""
        seen_categories = set()
        sample = []
        for slug in category_slugs:
            canonical = _canonical_category(slug)
            if not canonical or canonical in seen_categories:
                continue
            tiers = cls.tiers_for(slug, style)
            if not tiers:
                continue
            seen_categories.add(canonical)
            # Just the recommended tier as a representative example, not the full set.
            rec = next((t for t in tiers if t["tier"] == "recommended"), tiers[0])
            sample.append({"category": canonical, **rec})
            if len(sample) >= limit:
                break
        return sample
