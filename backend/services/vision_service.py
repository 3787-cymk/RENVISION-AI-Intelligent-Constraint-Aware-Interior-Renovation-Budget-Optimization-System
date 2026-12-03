from providers.vision_provider import VisionProvider
from services.analysis_utils import normalize_analysis, slugify, NON_ARCHITECTURAL_HINTS


def _strip_locked_surfaces(analysis: dict) -> dict:
    """Remove surface/finish items from locked_objects — they're always replaceable.

    This runs on every analysis load (fresh or cached) so that old DB records where
    wall paint / flooring / 'Yellow accent wall' were incorrectly locked get cleaned
    up automatically without needing a re-scan.
    """
    if not analysis:
        return analysis
    locked = analysis.get("locked_objects") or []
    cleaned = [
        obj for obj in locked
        if not any(
            hint in slugify(str(obj.get("type") or obj.get("name") or ""))
            for hint in NON_ARCHITECTURAL_HINTS
        )
        # Also never lock wall_paint / wall_color / accent_wall / tile_floor / flooring
        and not any(
            kw in slugify(str(obj.get("type") or obj.get("name") or ""))
            for kw in ("wall_paint", "wall_color", "accent_wall", "wall_finish",
                       "tile_floor", "flooring", "floor_finish", "ceiling_paint",
                       "coffered", "tray_ceiling", "tray")
        )
    ]
    if len(cleaned) != len(locked):
        # Move any stripped items into actionable_objects so they appear in Element Actions
        stripped = [o for o in locked if o not in cleaned]
        existing_actionable = list(analysis.get("actionable_objects") or [])
        existing_slugs = {o.get("slug") or slugify(str(o.get("name") or "")) for o in existing_actionable}
        for obj in stripped:
            slug = obj.get("slug") or slugify(str(obj.get("name") or ""))
            if slug not in existing_slugs:
                existing_actionable.append({**obj, "replaceable": True})
                existing_slugs.add(slug)
        analysis = dict(analysis)
        analysis["locked_objects"] = cleaned
        analysis["actionable_objects"] = existing_actionable
    return analysis


class VisionService:
    @classmethod
    async def analyze_room(cls, image_b64: str, mime_type: str, room_type_hint: str = None, reference_measurement_ft: float = None) -> dict:
        """Analyze the uploaded photograph. Fail loudly instead of returning mock rooms."""
        raw = await VisionProvider.analyze_image(
            image_b64, mime_type,
            room_type_hint=room_type_hint,
            reference_measurement_ft=reference_measurement_ft,
        )
        return _strip_locked_surfaces(normalize_analysis(raw))

    @classmethod
    def clean_cached_analysis(cls, analysis: dict) -> dict:
        """Apply surface-unlocking to a previously cached analysis loaded from DB."""
        if not analysis:
            return analysis
        return _strip_locked_surfaces(analysis)
