import re


ARCHITECTURAL_TYPES = {
    "wall", "walls", "window", "windows", "door", "doors", "ceiling",
    "floor", "floor_geometry", "opening", "openings", "architectural_opening",
    "column", "beam", "arch",
}

# Sub-types that merely contain a structural word ("wall_paint", "ceiling_fan",
# "window_treatment"...) but are actually replaceable surfaces/fixtures/decor.
# Without this, a naive startswith() check would force-lock them as permanent
# architecture just because their type string starts with "wall"/"door"/etc --
# which silently overrides the vision model's own replaceable=true flag and is
# why wall colour, curtains, light fixtures, and built-in shelving/cabinetry
# never changed between renovation designs.
NON_ARCHITECTURAL_HINTS = (
    "paint", "colour", "color", "finish", "wallpaper", "treatment", "curtain",
    "drape", "blind", "light", "fixture", "lamp", "hardware", "fan", "art",
    "picture", "mirror", "shelf", "shelving", "panel", "wainscot", "trim",
    "molding", "moulding", "decor", "rug", "tile", "flooring", "cabinet",
    "cabinetry", "millwork", "bookshelf", "built_in", "built-in", "wood_panel",
)


def slugify(value: str) -> str:
    text = (value or "").strip().lower()
    text = re.sub(r"[^a-z0-9]+", "_", text)
    return text.strip("_") or "item"


def _iter_objects(analysis: dict):
    for group in ("architectural_elements", "furniture", "fixtures", "decor", "surfaces"):
        for item in analysis.get(group) or []:
            if isinstance(item, dict):
                yield group, item


def is_architectural(item: dict, group: str | None = None) -> bool:
    if item.get("fixed") is True:
        # Only architectural_elements can be hard-fixed (walls, windows, doors).
        # Surfaces (wall paint, flooring) are NEVER locked even if the vision model
        # tags them fixed=True — paint and flooring are always replaceable by definition.
        if group in ("surfaces", "furniture", "fixtures", "decor"):
            return False
        return True
    # Respect the vision model's own call when it explicitly says something IS
    # replaceable -- previously only the False case was checked, so a True never
    # actually stopped the type-name heuristic further down from overriding it.
    if item.get("replaceable") is True:
        return False
    if item.get("replaceable") is False:
        # Even replaceable=False is overridden for surfaces — paint/flooring are
        # always actionable regardless of what the vision model returned.
        if group in ("surfaces", "furniture", "fixtures", "decor"):
            return False
        return True
    if group in ("surfaces", "furniture", "fixtures", "decor"):
        return False
    if group == "architectural_elements":
        # Even within architectural_elements, NON_ARCHITECTURAL_HINTS (paint, finish,
        # wallpaper, curtains...) are replaceable.
        obj_type = slugify(str(item.get("type") or item.get("name") or ""))
        if any(hint in obj_type for hint in NON_ARCHITECTURAL_HINTS):
            return False
        return True
    obj_type = slugify(str(item.get("type") or item.get("name") or ""))
    if any(hint in obj_type for hint in NON_ARCHITECTURAL_HINTS):
        return False
    if obj_type in ARCHITECTURAL_TYPES:
        return True
    return any(obj_type == t or obj_type.startswith(f"{t}_") for t in ("window", "door", "wall", "ceiling", "floor"))


def object_slug(item: dict) -> str:
    return slugify(str(item.get("type") or item.get("name") or item.get("id") or "item"))


def object_label(item: dict) -> str:
    return str(item.get("name") or item.get("type") or item.get("id") or "item")


def position_to_spatial(item: dict, fallback_index: int = 0, fallback_total: int = 1, group: str | None = None) -> dict | None:
    pos = item.get("position") or {}
    if isinstance(pos, dict) and all(k in pos for k in ("x", "y")):
        x = int(pos.get("x", 0) or 0)
        y = int(pos.get("y", 0) or 0)
        w = int(pos.get("width") or pos.get("w") or 10)
        h = int(pos.get("height") or pos.get("h") or 10)
    else:
        # The vision model sometimes omits "position" entirely, especially under a
        # compact-JSON prompt. If this happened for every object, both the 2D
        # blueprint and the 3D view rendered nothing (or the same generic grid
        # pattern for any room with a similar furniture count) with no visible
        # error. Synthesize a distinct, non-overlapping layout instead -- using a
        # hash of the item's own name/type so two DIFFERENT rooms with a similar
        # number of items still get visually different generated layouts, rather
        # than a layout that's a pure function of (index, count) alone.
        name_hash = sum(ord(c) for c in (object_label(item) + object_slug(item)))
        cols = max(1, min(4, round(fallback_total ** 0.5) or 1))
        row, col = divmod(fallback_index, cols)
        rows = max(1, -(-fallback_total // cols))
        w, h = 16, 16
        if group == "architectural_elements":
            x = 5 + (name_hash * 7 + fallback_index * 30) % 85
            y = 4
            w, h = 18, 8
        else:
            jitter_x = (name_hash % 11) - 5  # -5..+5
            jitter_y = (name_hash % 7) - 3   # -3..+3
            x = max(2, min(90, 8 + col * (80 // max(cols, 1)) + jitter_x))
            y = max(10, min(88, 15 + row * (70 // max(rows, 1)) + jitter_y))
    return {
        "name": object_label(item),
        "x": x,
        "y": y,
        "w": max(w, 4),
        "h": max(h, 4),
        "type": object_slug(item),
    }


def normalize_analysis(raw: dict) -> dict:
    """Attach compatibility fields used by the existing frontend."""
    analysis = dict(raw or {})
    for key in ("architectural_elements", "furniture", "fixtures", "decor", "surfaces", "spatial_relationships"):
        if not isinstance(analysis.get(key), list):
            analysis[key] = []

    if not isinstance(analysis.get("camera"), dict):
        analysis["camera"] = {}

    detected = []
    spatial_map = []
    actionable = []
    locked = []

    all_items = list(_iter_objects(analysis))
    total_items = len(all_items)
    for idx, (group, item) in enumerate(all_items):
        label = object_label(item)
        slug = object_slug(item)
        if label and label not in detected:
            detected.append(label)
        spatial = position_to_spatial(item, fallback_index=idx, fallback_total=total_items, group=group)
        if spatial:
            spatial_map.append(spatial)
        entry = {
            "id": item.get("id") or slug,
            "name": label,
            "type": item.get("type") or slug,
            "slug": slug,
            "description": item.get("description", ""),
            "replaceable": not is_architectural(item, group),
            "group": group,
        }
        if entry["replaceable"]:
            actionable.append(entry)
        else:
            locked.append(entry)

    # Preserve any pre-existing detected_objects strings (older payloads)
    if not detected and isinstance(analysis.get("detected_objects"), list):
        detected = [str(x) for x in analysis["detected_objects"]]
        for name in detected:
            slug = slugify(name)
            architectural = slug in ARCHITECTURAL_TYPES or (
                not any(hint in slug for hint in NON_ARCHITECTURAL_HINTS)
                and any(slug == t or slug.startswith(f"{t}_") for t in ("window", "door", "wall", "ceiling", "floor"))
            )
            entry = {
                "id": slug,
                "name": name,
                "type": slug,
                "slug": slug,
                "description": "",
                "replaceable": not architectural,
                "group": "architectural_elements" if architectural else "furniture",
            }
            if architectural:
                locked.append(entry)
            else:
                actionable.append(entry)

    analysis["detected_objects"] = detected
    analysis["spatial_map"] = analysis.get("spatial_map") or spatial_map
    # A top-down layout derived from the front-view boxes above, for the 2D plan and 3D view.
    # (spatial_map itself stays in image/photo coordinates because the door/window pixel
    # protection mask in the renderer depends on those raw coordinates.)
    analysis["floor_map"] = build_floor_map(all_items)
    analysis["actionable_objects"] = actionable
    # Hard-filter locked_objects: surfaces (paint, flooring, finishes) are NEVER locked
    # even if a previous cached analysis or the vision model tagged them as fixed.
    locked = [
        obj for obj in locked
        if not any(hint in slugify(str(obj.get("type") or obj.get("name") or ""))
                   for hint in NON_ARCHITECTURAL_HINTS)
    ]
    analysis["locked_objects"] = locked
    analysis["room_type"] = analysis.get("room_type") or "indoor space"
    analysis["confidence_scores"] = analysis.get("confidence_scores") or {}
    return analysis


# Big wall/floor/ceiling rectangles are the room *shell*, not layout objects — they fill the
# whole frame and are meaningless (and distracting) in a top-down plan.
_SHELL_TYPES = ("wall", "ceiling", "floor")


# Clean plan footprints (width%, depth%) per furniture type, so the 2D map reads as a real
# floor plan instead of a random pile of equal boxes.
_PLAN_FOOTPRINT = {
    "bed": (30, 26), "double_bed": (32, 26), "daybed": (28, 20),
    "sofa": (32, 16), "couch": (32, 16), "sectional": (36, 20), "loveseat": (24, 14),
    "wardrobe": (22, 12), "cabinet": (20, 12), "bookshelf": (22, 12), "bookcase": (22, 12),
    "shelf": (18, 10), "tv_console": (26, 10), "sideboard": (24, 10), "dresser": (20, 12),
    "desk": (24, 12), "table": (20, 16), "dining_table": (26, 20), "coffee_table": (18, 12),
    "side_table": (10, 10), "nightstand": (10, 10), "chair": (10, 10), "armchair": (14, 14),
    "stool": (8, 8), "bench": (22, 10), "rug": (34, 24), "plant": (10, 10),
    "lamp": (8, 8), "floor_lamp": (8, 8),
}
_DEFAULT_FOOTPRINT = (16, 12)


def _footprint(type_slug: str):
    for key, size in _PLAN_FOOTPRINT.items():
        if key in type_slug:
            return size
    return _DEFAULT_FOOTPRINT


def build_floor_map(all_items: list) -> list[dict]:
    """Build a clean, non-overlapping top-down floor plan.

    When items have explicit position data (from vision model or local fallback),
    those positions are used directly — giving accurate desk/chair/shelf placement.
    Items without positions are laid out in rows below the positioned items.
    """
    total = len(all_items)
    openings, positioned, unpositioned = [], [], []

    for idx, (group, item) in enumerate(all_items):
        box = position_to_spatial(item, fallback_index=idx, fallback_total=total, group=group)
        if not box:
            continue
        t = slugify(str(box.get("type") or ""))
        # Skip room-shell objects (large wall/floor/ceiling planes)
        if any(s in t for s in _SHELL_TYPES) and (box["w"] >= 60 or box["h"] >= 55):
            continue
        has_real_pos = isinstance(item.get("position"), dict) and "x" in item.get("position", {})
        entry = {"name": box["name"], "type": t, "_x": box["x"], "_y": box["y"],
                 "_w": box["w"], "_h": box["h"], "_has_pos": has_real_pos}
        if any(k in t for k in ("window", "door", "opening")):
            openings.append(entry)
        elif has_real_pos:
            positioned.append(entry)
        else:
            unpositioned.append(entry)

    # Deduplicate by type+name
    seen_name_type: set = set()
    deduped_pos, deduped_unpos = [], []
    for e in positioned:
        key = (e["type"], e["name"][:20])
        if key not in seen_name_type:
            seen_name_type.add(key)
            deduped_pos.append(e)
    for e in unpositioned:
        key = (e["type"], e["name"][:20])
        if key not in seen_name_type:
            seen_name_type.add(key)
            deduped_unpos.append(e)

    # Cap at 2 of any same type
    type_seen: dict = {}
    furniture = []
    for e in deduped_pos + deduped_unpos:
        t = e["type"]
        type_seen[t] = type_seen.get(t, 0) + 1
        if type_seen[t] <= 2:
            furniture.append(e)

    floor: list[dict] = []
    occupied: list[tuple] = []

    def _overlaps(x, y, w, h) -> bool:
        for ox, oy, ow, oh in occupied:
            if x < ox + ow + 2 and x + w + 2 > ox and y < oy + oh + 2 and y + h + 2 > oy:
                return True
        return False

    def _place(name, typ, x, y, w, h):
        floor.append({"name": name, "type": typ, "x": int(x), "y": int(y), "w": w, "h": h})
        occupied.append((x, y, w, h))

    def _find_spot(w, h, start_x=3, start_y=14, max_y=90):
        y = start_y
        while y + h <= max_y:
            x = start_x
            while x + w <= 95:
                if not _overlaps(x, y, w, h):
                    return x, y
                x += 4
            y += 4
        return None

    # 1. Doors/windows along the back wall
    openings.sort(key=lambda e: e["_x"])
    ox = 3
    for e in openings:
        pw = 16
        if ox + pw > 97:
            break
        _place(e["name"], e["type"], ox, 3, pw, 5)
        ox += pw + 4

    LARGE_TYPES = ("bed", "sofa", "couch", "sectional", "desk", "dining_table")
    WALL_TYPES = ("wardrobe", "cabinet", "bookcase", "bookshelf", "shelf", "shelving",
                  "tv_console", "sideboard", "dresser")

    # 2. Positioned items — use their actual x/y from vision/fallback
    for e in [f for f in furniture if f.get("_has_pos")]:
        w, h = _footprint(e["type"])
        # Map image-space x,y% to floor-plan coords directly
        # The positions are already in % of the image, which maps to % of floor
        fx = max(3, min(97 - w, int(e["_x"]) - w // 2))
        fy = max(12, min(96 - h, int(e["_y"]) - h // 2))
        if not _overlaps(fx, fy, w, h):
            _place(e["name"], e["type"], fx, fy, w, h)
        else:
            # Try nearby spot
            spot = _find_spot(w, h, max(3, fx - 10), max(12, fy - 10))
            if spot:
                _place(e["name"], e["type"], spot[0], spot[1], w, h)

    # 3. Large furniture without positions — centered back-middle
    back_y = 18
    for e in [f for f in furniture if not f.get("_has_pos") and any(k in f["type"] for k in LARGE_TYPES)]:
        w, h = _footprint(e["type"])
        cx = max(3, (95 - w) // 2)
        if not _overlaps(cx, back_y, w, h):
            _place(e["name"], e["type"], cx, back_y, w, h)
            back_y += h + 5
        else:
            spot = _find_spot(w, h, 3, back_y)
            if spot:
                _place(e["name"], e["type"], spot[0], spot[1], w, h)

    # 4. Wall storage — right wall
    wall_y = 16
    for e in [f for f in furniture if not f.get("_has_pos") and any(k in f["type"] for k in WALL_TYPES)]:
        w, h = _footprint(e["type"])
        wx = 95 - w
        if not _overlaps(wx, wall_y, w, h):
            _place(e["name"], e["type"], wx, wall_y, w, h)
            wall_y += h + 4
        else:
            spot = _find_spot(w, h, 60, 14)
            if spot:
                _place(e["name"], e["type"], spot[0], spot[1], w, h)

    # 5. Small items — nightstands flanking bed, then general placement
    beds = [item for item in floor if "bed" in item.get("type", "")]
    ns_count = 0
    for e in [f for f in furniture if not f.get("_has_pos")
              and not any(k in f["type"] for k in LARGE_TYPES + WALL_TYPES)]:
        w, h = _footprint(e["type"])
        placed = False
        if ("nightstand" in e["type"] or "side_table" in e["type"]) and beds:
            bed = beds[0]
            bx, by, bw, bh = bed["x"], bed["y"], bed["w"], bed["h"]
            cx = bx - w - 3 if ns_count == 0 else bx + bw + 3
            cy = by + (bh - h) // 2
            if cx >= 2 and cx + w <= 95 and not _overlaps(cx, cy, w, h):
                _place(e["name"], e["type"], cx, cy, w, h)
                ns_count += 1
                placed = True
        if not placed:
            spot = _find_spot(w, h, 3, 14)
            if spot:
                _place(e["name"], e["type"], spot[0], spot[1], w, h)

    return floor


def compose_design_layout(analysis: dict, plan_items: list | None = None) -> list[dict]:
    """Merge architecture + the SELECTED renovation plan into one 2D/3D layout.

    Original detections stay for doors/windows. Removed furniture is dropped.
    ADD items get a real footprint in leftover floor space so 2D/3D match the plan.
    """
    base = list((analysis or {}).get("floor_map") or (analysis or {}).get("spatial_map") or [])
    plan_items = plan_items or []
    if not plan_items:
        return base

    removed = set()
    for item in plan_items:
        if item.get("tier") == "none" or item.get("decision") == "REMOVE":
            cat = slugify(str(item.get("category") or item.get("name") or ""))
            removed.add(cat)
            removed.add(slugify(str(item.get("name") or "")))

    def _is_removed(entry: dict) -> bool:
        t = slugify(str(entry.get("type") or entry.get("name") or ""))
        n = slugify(str(entry.get("name") or ""))
        if any(k in t for k in ("window", "door", "opening")):
            return False
        for r in removed:
            if not r:
                continue
            if r in t or t in r or r in n or n in r:
                return True
        return False

    layout = [dict(e) for e in base if not _is_removed(e)]
    occupied = [(e.get("x", 0), e.get("y", 0), e.get("w", 10), e.get("h", 10)) for e in layout]

    def _fits(x, y, w, h):
        if x < 2 or y < 12 or x + w > 97 or y + h > 96:
            return False
        for ox, oy, ow, oh in occupied:
            if x < ox + ow and x + w > ox and y < oy + oh and y + h > oy:
                return False
        return True

    adds = [
        item for item in plan_items
        if (str(item.get("category") or "").startswith("add_") or item.get("decision") == "ADD")
        and item.get("tier") not in ("none",)
    ]
    cursor_x, cursor_y = 6, 70
    for item in adds:
        slug = slugify(str(item.get("category") or item.get("name") or "decor")).removeprefix("add_")
        w, d = _footprint(slug)
        placed = False
        for y in range(18, 90, 8):
            for x in range(4, 90, 8):
                if _fits(x, y, w, d):
                    layout.append({
                        "name": item.get("name") or slug,
                        "type": slug,
                        "x": x,
                        "y": y,
                        "w": w,
                        "h": d,
                        "decision": "ADD",
                    })
                    occupied.append((x, y, w, d))
                    placed = True
                    break
            if placed:
                break
        if not placed:
            layout.append({
                "name": item.get("name") or slug,
                "type": slug,
                "x": cursor_x,
                "y": cursor_y,
                "w": w,
                "h": d,
                "decision": "ADD",
            })
            cursor_x += w + 4
    return layout


def summarize_architecture(analysis: dict) -> list[str]:
    lines = []
    for item in analysis.get("architectural_elements") or []:
        lines.append(f"- {object_label(item)} ({item.get('type')}): {item.get('description', '')} position={item.get('position')}")
    for rel in analysis.get("spatial_relationships") or []:
        lines.append(f"- relationship: {rel}")
    camera = analysis.get("camera") or {}
    if camera:
        lines.append(f"- camera: {camera}")
    return lines


def summarize_interior(analysis: dict) -> list[str]:
    lines = []
    for group in ("furniture", "fixtures", "decor", "surfaces"):
        for item in analysis.get(group) or []:
            lines.append(f"- [{group}] {object_label(item)} ({item.get('type')}): {item.get('description', '')} position={item.get('position')}")
    return lines
