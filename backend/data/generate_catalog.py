import csv

# Real-ish INR price baselines per category at "budget" tier for the Indian home-renovation
# market. Recommended ≈ 2.2x budget, Dream ≈ 4.6x budget — modeled on typical spreads between
# entry-level, mid-range, and premium furniture/finish pricing.
CATEGORY_BASE = {
    "bed":            9000,
    "wardrobe":       8000,
    "sofa":          13000,
    "armchair":       5000,
    "dining_table":  12000,
    "office_desk":    4500,
    "chair":          2000,
    "tv_console":     6000,
    "wall_paint":     3500,
    "flooring":       7000,
    "ceiling_light":  2200,
    "curtains":       2000,
}

CATEGORY_LABEL = {
    "bed": "bed",
    "wardrobe": "wardrobe",
    "sofa": "sofa",
    "armchair": "armchair",
    "dining_table": "dining table",
    "office_desk": "desk",
    "chair": "chair",
    "tv_console": "TV console",
    "wall_paint": "wall finish",
    "flooring": "flooring",
    "ceiling_light": "ceiling light",
    "curtains": "curtains",
}

# Style vocabulary — kept consistent with STYLE_PERSONALITY in backend/services/image_service.py
# so the text the image model sees and the text the planner/catalog sees tell the same story.
STYLE_VOCAB = {
    "modern": {
        "adjectives": ["sleek", "streamlined", "matte-finish"],
        "materials": ["matte black metal", "warm walnut veneer", "brushed steel"],
        "colors": ["charcoal", "warm white", "deep navy accent"],
    },
    "luxury": {
        "adjectives": ["tailored", "statement", "hand-finished"],
        "materials": ["Italian marble", "brushed brass", "velvet upholstery"],
        "colors": ["emerald", "deep burgundy", "warm gold accent"],
    },
    "minimal": {
        "adjectives": ["pared-back", "understated", "clean-lined"],
        "materials": ["natural oak", "matte-white laminate", "linen"],
        "colors": ["warm white", "soft grey", "natural wood tone"],
    },
    "scandinavian": {
        "adjectives": ["light", "cosy", "functional"],
        "materials": ["light ash wood", "boucle fabric", "woven wool"],
        "colors": ["soft white", "pale oak", "dusty blue accent"],
    },
    "industrial": {
        "adjectives": ["raw-finish", "utilitarian", "structural"],
        "materials": ["blackened iron", "reclaimed wood", "aged leather"],
        "colors": ["charcoal black", "rust", "concrete grey"],
    },
    "bohemian": {
        "adjectives": ["layered", "eclectic", "handcrafted"],
        "materials": ["rattan", "jute weave", "hand-block-printed fabric"],
        "colors": ["terracotta", "mustard", "deep forest green"],
    },
    "traditional": {
        "adjectives": ["classic", "carved", "richly finished"],
        "materials": ["solid teak", "brocade upholstery", "polished brass"],
        "colors": ["mahogany brown", "deep maroon", "warm gold"],
    },
    "coastal": {
        "adjectives": ["breezy", "relaxed", "sun-washed"],
        "materials": ["whitewashed wood", "woven rattan", "linen"],
        "colors": ["sandy beige", "soft ocean blue", "crisp white"],
    },
}

TIERS = [
    ("budget", 1.0, 5, 3, 6),
    ("recommended", 2.2, 8, 5, 8),
    ("dream", 4.6, 10, 6, 9),
]

rows = []
for category, base_price in CATEGORY_BASE.items():
    label = CATEGORY_LABEL[category]
    for style, vocab in STYLE_VOCAB.items():
        for i, (tier, mult, aesthetics, storage, functionality) in enumerate(TIERS):
            adj = vocab["adjectives"][i % len(vocab["adjectives"])]
            material = vocab["materials"][i % len(vocab["materials"])]
            color = vocab["colors"][i % len(vocab["colors"])]
            color_phrase = color if color.endswith("tone") or color.endswith("accent") else f"{color} tone"
            price = int(round(base_price * mult / 100.0)) * 100  # round to nearest 100
            tier_label = {"budget": "Budget", "recommended": "Quality", "dream": "Premium"}[tier]
            name = f"{tier_label} {adj.title()} {label.title()} — {material.title()}"
            description = f"{adj.capitalize()} {label} in {material}, {color_phrase} — fits a {style.replace('_', ' ')} scheme."
            rows.append({
                "category": category,
                "style": style,
                "tier": tier,
                "name": name,
                "price_inr": price,
                "aesthetics": aesthetics,
                "storage": storage if category in ("wardrobe", "tv_console", "bed", "dining_table") else 0,
                "functionality": functionality,
                "description": description,
            })

with open("/home/claude/furniture_catalog.csv", "w", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=["category", "style", "tier", "name", "price_inr", "aesthetics", "storage", "functionality", "description"])
    writer.writeheader()
    writer.writerows(rows)

print(f"Wrote {len(rows)} rows")
