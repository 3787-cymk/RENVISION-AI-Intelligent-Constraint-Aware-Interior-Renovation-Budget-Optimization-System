import json
from pathlib import Path
from services.analysis_utils import normalize_analysis, is_architectural
from services.optimization_service import OptimizationService
from services.image_service import ImageService
from services.plan_service import PlanService


def test_normalize_keeps_detected_furniture_without_inventing_room_stock():
    raw = {
        "room_type": "study room",
        "architectural_elements": [
            {"id": "w1", "type": "window", "name": "Left window", "description": "window on left", "position": {"x": 8, "y": 12, "width": 20, "height": 40}, "fixed": True}
        ],
        "furniture": [
            {"id": "d1", "type": "desk", "name": "Desk", "description": "wood desk", "position": {"x": 40, "y": 50, "width": 30, "height": 20}, "replaceable": True},
            {"id": "c1", "type": "chair", "name": "Chair", "description": "office chair", "position": {"x": 45, "y": 70, "width": 12, "height": 12}, "replaceable": True},
        ],
        "fixtures": [],
        "decor": [],
        "surfaces": [{"id": "p1", "type": "wall_paint", "name": "Walls", "replaceable": True, "position": {"x": 0, "y": 0, "width": 100, "height": 40}}],
        "spatial_relationships": ["window on the left wall"],
        "camera": {"viewpoint": "from doorway", "perspective": "eye-level"},
    }
    analysis = normalize_analysis(raw)
    slugs = {obj["slug"] for obj in analysis["actionable_objects"]}
    locked = {obj["slug"] for obj in analysis["locked_objects"]}
    assert "desk" in slugs
    assert "chair" in slugs
    assert "sofa" not in slugs
    assert "bed" not in slugs
    assert "window" in locked or "left_window" in locked


def test_optimizer_does_not_inject_living_room_catalog_into_study():
    analysis = normalize_analysis({
        "room_type": "study",
        "furniture": [
            {"type": "desk", "name": "Desk", "replaceable": True},
            {"type": "chair", "name": "Chair", "replaceable": True},
        ],
        "architectural_elements": [{"type": "window", "name": "Window", "fixed": True}],
        "surfaces": [{"type": "wall_paint", "name": "Walls", "replaceable": True}],
    })
    items, cost, scores = OptimizationService.optimize(
        "study",
        50000,
        {"aesthetics": 0.8, "storage": 0.4, "functionality": 0.7},
        [],
        ["desk", "chair", "wall_paint"],
        [],
        analysis=analysis,
        adds=["plant"],
    )
    cats = {item["category"] for item in items}
    assert "desk" in cats
    assert "sofa" not in cats
    assert "bed" not in cats
    assert any(item["category"].startswith("add_") for item in items)
    assert cost <= 50000
    assert scores["overall"] >= 0


def test_budget_drop_reduces_cost():
    analysis = normalize_analysis({
        "room_type": "living room",
        "furniture": [{"type": "sofa", "name": "Sofa", "replaceable": True}],
        "surfaces": [{"type": "wall_paint", "name": "Walls", "replaceable": True}],
    })
    high_items, high_cost, _ = OptimizationService.optimize(
        "living room", 100000, {"aesthetics": 1, "storage": 0.2, "functionality": 0.5},
        [], ["sofa", "wall_paint"], [], analysis=analysis, adds=[]
    )
    low_items, low_cost, _ = OptimizationService.optimize(
        "living room", 50000, {"aesthetics": 1, "storage": 0.2, "functionality": 0.5},
        [], ["sofa", "wall_paint"], [], analysis=analysis, adds=[]
    )
    assert low_cost <= high_cost
    explanation = OptimizationService.explain_budget_change(high_items, high_cost, low_items, low_cost)
    assert "previous_cost" in explanation
    assert explanation["saved_amount"] == high_cost - low_cost


def test_edit_prompt_is_image_edit_not_new_room():
    analysis = normalize_analysis({
        "room_type": "bedroom",
        "architectural_elements": [{"type": "window", "name": "Left window", "description": "on the left", "fixed": True}],
        "furniture": [{"type": "bed", "name": "Bed", "replaceable": True}],
        "camera": {"viewpoint": "from the door"},
    })
    prompt = ImageService.build_edit_instruction(
        analysis,
        "Scandinavian",
        [{"name": "New bed", "tier": "recommended", "category": "bed", "cost": 18000, "description": "replace bed in place"}],
        idea={"title": "Warm Scandinavian Bedroom", "direction": "light oak and linen", "style_keywords": "oak, linen"},
        constraints={"keeps": [], "changes": ["bed"], "removes": [], "adds": []},
    )
    assert "EDIT THE PROVIDED IMAGE" in prompt
    assert "Do not generate a different room" in prompt
    assert "Left window" in prompt
    assert "Warm Scandinavian Bedroom" in prompt
    src = Path(__file__).resolve().parents[1].joinpath("services", "image_service.py").read_text()
    assert "pollinations" not in src.lower()


def test_local_sdxl_prompt_is_short_and_has_no_raw_json():
    """
    Plain SDXL/SDXL-Turbo img2img has no instruction-following ability and its
    CLIP text encoder truncates at 77 tokens, so the full multi-paragraph
    instruction (headers + JSON blobs) must never be sent to it directly --
    it must be condensed to a short, dense, plain-language prompt first.
    """
    from providers.local_sdxl_provider import _condense_prompt

    analysis = normalize_analysis({
        "room_type": "bedroom",
        "architectural_elements": [{"type": "window", "name": "Left window", "fixed": True}],
        "furniture": [{"type": "bed", "name": "Bed", "replaceable": True}],
    })
    instruction = ImageService.build_edit_instruction(
        analysis,
        "Scandinavian",
        [{"name": "New oak bed", "tier": "recommended", "category": "bed", "cost": 18000, "description": "x"}],
        constraints={"keeps": [], "changes": ["bed"], "removes": [], "adds": []},
    )
    prompt, _is_sparse = _condense_prompt(instruction)
    assert len(prompt) < 420
    assert "RENOVATION PLAN" not in prompt
    assert "{" not in prompt
    assert "bedroom" in prompt
    assert "Scandinavian" in prompt
    assert "New oak bed" in prompt


def test_remove_action_only_targets_that_object():
    analysis = normalize_analysis({
        "room_type": "living room",
        "furniture": [
            {"type": "sofa", "name": "Sofa", "replaceable": True},
            {"type": "table", "name": "Coffee table", "replaceable": True},
        ],
    })
    options = PlanService._local_item_options(
        analysis, {"style": "Modern Minimal", "adds": []}, analysis["actionable_objects"],
        [], [], ["table"], ["sofa"], "Modern Minimal"
    )
    by_cat = {o["category"]: o for o in options}
    assert by_cat["sofa"]["action"] == "remove"
    assert by_cat["table"]["action"] == "change" or any(t.get("tier") != "none" for t in by_cat["table"]["tiers"])
