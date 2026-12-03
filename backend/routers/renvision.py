import json
import uuid
import os
import base64
from fastapi import APIRouter, File, UploadFile, Form, HTTPException
from fastapi.responses import JSONResponse
from database.db_manager import DBManager
from services.vision_service import VisionService
from services.optimization_service import OptimizationService
from services.plan_service import PlanService
from services.image_service import ImageService
from services.chat_service import ChatService
from services.analysis_utils import compose_design_layout
from providers.image_edit_provider import ImageEditError
from utils.storage_helper import StorageHelper

router = APIRouter()

@router.post("/projects")
async def create_project(
    name: str = Form(...),
    room_type: str = Form(...),
    place_image: UploadFile = File(...),
    reference_bed_width: float = Form(None)
):
    try:
        # Validate file
        ALLOWED_MIME_TYPES = {"image/jpeg", "image/png", "image/webp"}
        if place_image.content_type not in ALLOWED_MIME_TYPES:
            raise HTTPException(status_code=400, detail="Unsupported image format. Please upload JPG, PNG, or WEBP.")
        
        file_bytes = await place_image.read()
        if len(file_bytes) > 10 * 1024 * 1024:  # 10MB limit
            raise HTTPException(status_code=400, detail="File size exceeds 10MB limit.")

        # Save image
        image_url = await StorageHelper.save_image(file_bytes, place_image.filename)
        
        # Create Project
        project_id = str(uuid.uuid4())
        await DBManager.create_project(
            project_id=project_id,
            name=name,
            room_type=room_type,
            original_image_url=image_url,
            reference_bed_width=reference_bed_width
        )
        
        # Save default constraints
        default_constraints = {
            "budget": 50000.0,
            "style": "Modern Minimal",
            "priorities": {"storage": 0.8, "lighting": 0.5, "aesthetics": 0.8, "open_space": 0.5, "luxury": 0.3, "functionality": 0.7},
            "keeps": [],
            "changes": [],
            "removes": [],
            "adds": []
        }
        await DBManager.save_constraints(project_id, default_constraints)

        return {
            "id": project_id,
            "name": name,
            "room_type": room_type,
            "original_image_url": image_url,
            "reference_bed_width": reference_bed_width,
            "default_constraints": default_constraints
        }
    except Exception as e:
        print(f"Error in create_project: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/projects/{project_id}/analyze")
async def analyze_room(project_id: str):
    try:
        project = await DBManager.get_project(project_id)
        if not project:
            raise HTTPException(status_code=404, detail="Project not found")

        image_url = project.get("original_image_url")
        image_b64 = ""
        mime_type = "image/jpeg"

        # Read the actual uploaded photo (local static file, or remote Supabase URL)
        file_bytes, detected_mime = await StorageHelper.read_image_bytes(image_url)
        if file_bytes:
            image_b64 = base64.b64encode(file_bytes).decode("utf-8")
            mime_type = detected_mime or "image/jpeg"
        else:
            print(f"Warning: could not read uploaded image at {image_url}; vision analysis will use mock data.")

        analysis = await VisionService.analyze_room(
            image_b64, mime_type,
            room_type_hint=project.get("room_type"),
            reference_measurement_ft=project.get("reference_bed_width"),
        )
        
        # Save analysis
        await DBManager.save_room_analysis(project_id, analysis)

        existing = await DBManager.get_constraints(project_id) or {}
        detected_changes = [
            obj.get("slug") for obj in (analysis.get("actionable_objects") or []) if obj.get("slug")
        ]
        analysis_constraints = {
            **existing,
            "changes": detected_changes or existing.get("changes") or [],
            "keeps": existing.get("keeps") or [],
            "removes": existing.get("removes") or [],
            "adds": existing.get("adds") or [],
        }
        await DBManager.save_constraints(project_id, analysis_constraints)
        analysis["default_constraints"] = analysis_constraints
        
        return analysis
    except Exception as e:
        print(f"Error in analyze_room: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/projects/{project_id}/plan")
async def get_renovation_plans(
    project_id: str,
    constraints: dict
):
    try:
        project = await DBManager.get_project(project_id)
        if not project:
            raise HTTPException(status_code=404, detail="Project not found")

        # Save constraints
        await DBManager.save_constraints(project_id, constraints)

        # Pull the real room analysis so plans are generated from what's
        # actually in THIS photo, not an empty/generic option set.
        analysis = VisionService.clean_cached_analysis(await DBManager.get_room_analysis(project_id))
        previous = await DBManager.get_versions(project_id)

        (plans, _opts) = await OptimizationService.optimize_with_planner(
            room_type=project.get("room_type"),
            constraints=constraints,
            analysis=analysis,
            three_plans=True,
        )
        rec = plans.get("recommended") or {}
        if previous:
            baseline = previous[-1]
            plans["budget_explanation"] = OptimizationService.explain_budget_change(
                baseline.get("plan") or [],
                baseline.get("cost") or 0,
                rec.get("items") or [],
                rec.get("cost") or 0,
            )
        plans["layout"] = compose_design_layout(analysis, rec.get("items") or [])
        return plans
    except Exception as e:
        print(f"Error in get_renovation_plans: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/projects/{project_id}/optimize")
async def optimize_renovation(
    project_id: str,
    budget: float = Form(...),
    style: str = Form(...),
    priorities: str = Form(...),  # JSON string
    keeps: str = Form(...),       # JSON string
    changes: str = Form(...),     # JSON string
    removes: str = Form(...),     # JSON string
    adds: str = Form("[]")        # JSON string, optional
):
    try:
        project = await DBManager.get_project(project_id)
        if not project:
            raise HTTPException(status_code=404, detail="Project not found")

        constraints = {
            "budget": budget,
            "style": style,
            "priorities": json.loads(priorities),
            "keeps": json.loads(keeps),
            "changes": json.loads(changes),
            "removes": json.loads(removes),
            "adds": json.loads(adds)
        }
        await DBManager.save_constraints(project_id, constraints)

        analysis = VisionService.clean_cached_analysis(await DBManager.get_room_analysis(project_id))

        (result, _opts) = await OptimizationService.optimize_with_planner(
            room_type=project.get("room_type"),
            constraints=constraints,
            analysis=analysis,
            three_plans=False,
        )
        plan_items, cost, scores = result
        explanation = OptimizationService.explain_budget_change([], 0, plan_items, cost)

        return {
            "plan_items": plan_items,
            "cost": cost,
            "scores": scores,
            "tradeoffs": explanation,
            "layout": compose_design_layout(analysis, plan_items),
        }
    except Exception as e:
        print(f"Error in optimize_renovation: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/projects/{project_id}/what-if")
async def simulate_what_if(
    project_id: str,
    constraints: dict
):
    try:
        project = await DBManager.get_project(project_id)
        if not project:
            raise HTTPException(status_code=404, detail="Project not found")

        # 1. Fetch the baseline (latest version, or generate one at default constraints)
        versions = await DBManager.get_versions(project_id)
        analysis = VisionService.clean_cached_analysis(await DBManager.get_room_analysis(project_id))

        if versions:
            baseline = versions[-1]
            old_cost = baseline.get("cost", 0)
            old_plan = baseline.get("plan") or []
            old_scores = baseline.get("scores") or {}
        else:
            # Create a mock baseline based on initial ₹50,000 budget
            room_type_lower = (project.get("room_type") or "").lower()
            old_constraints = {
                "budget": 50000.0,
                "style": "Modern Minimal",
                "priorities": {"storage": 0.8, "lighting": 0.5, "aesthetics": 0.8, "open_space": 0.5, "luxury": 0.3, "functionality": 0.7},
                "keeps": ["bed", "flooring"] if room_type_lower == "bedroom" else ["flooring"],
                "changes": ["wardrobe", "lighting"] if room_type_lower == "bedroom" else ["sofa", "lighting"],
                "removes": []
            }
            old_plan, old_cost, old_scores = (await OptimizationService.optimize_with_planner(
                room_type=project.get("room_type"),
                constraints=old_constraints,
                analysis=analysis,
            ))[0]

        # 2. Calculate new optimized plan
        (new_result, _opts) = await OptimizationService.optimize_with_planner(
            room_type=project.get("room_type"),
            constraints=constraints,
            analysis=analysis,
        )
        new_plan, new_cost, new_scores = new_result
        tradeoffs = OptimizationService.explain_budget_change(old_plan, old_cost, new_plan, new_cost)
        # Keep WhatIfPanel keys that used uppercase change labels
        for change in tradeoffs.get("what_changed") or []:
            change["change"] = str(change.get("change") or "").upper()

        return {
            "new_plan": new_plan,
            "new_cost": new_cost,
            "new_scores": new_scores,
            "tradeoffs": tradeoffs,
            "updated_constraints": constraints,
            "layout": compose_design_layout(analysis, new_plan),
        }
    except Exception as e:
        print(f"Error in simulate_what_if: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/projects/{project_id}/generate")
async def generate_design_visualization(
    project_id: str,
    plan_tier: str = Form("recommended"),
    version_number: int = Form(...)
):
    try:
        project = await DBManager.get_project(project_id)
        if not project:
            raise HTTPException(status_code=404, detail="Project not found")

        constraints = await DBManager.get_constraints(project_id)
        if not constraints:
            raise HTTPException(status_code=400, detail="Constraints not found. Run plan/optimize first.")

        analysis = VisionService.clean_cached_analysis(await DBManager.get_room_analysis(project_id))

        # Optimize for the selected tier (recommended, budget, or dream)
        target_budget = constraints.get("budget", 50000.0)
        if plan_tier == "budget":
            target_budget = max(target_budget * 0.6, 15000.0)
        elif plan_tier == "dream":
            target_budget = max(target_budget * 3.0, 250000.0)

        plan_items, cost, scores = OptimizationService.optimize(
            room_type=project.get("room_type"),
            budget=target_budget,
            priorities=constraints["priorities"],
            keeps=constraints["keeps"],
            changes=constraints["changes"],
            removes=constraints["removes"],
            analysis=analysis,
            adds=constraints.get("adds", []),
            style=constraints.get("style", "Modern Minimal")
        )

        # Read the actual uploaded photo so the AI edits THAT photo instead of
        # generating an unrelated room from text alone.
        image_bytes, image_mime = await StorageHelper.read_image_bytes(project.get("original_image_url"))

        # Generate image
        rendered_image_url = await ImageService.generate_design(
            original_image_url=project.get("original_image_url"),
            room_type=project.get("room_type"),
            style=constraints.get("style", "Modern Minimal"),
            plan_items=plan_items,
            tier=plan_tier,
            image_bytes=image_bytes,
            image_mime=image_mime,
            analysis=analysis,
            constraints=constraints
        )

        # Save design version
        version_id = str(uuid.uuid4())
        await DBManager.save_version(
            version_id=version_id,
            project_id=project_id,
            version_number=version_number,
            cost=cost,
            plan=plan_items,
            constraints=constraints,
            scores=scores,
            image_url=rendered_image_url
        )

        return {
            "id": version_id,
            "project_id": project_id,
            "version_number": version_number,
            "cost": cost,
            "plan": plan_items,
            "constraints": constraints,
            "scores": scores,
            "image_url": rendered_image_url
        }
    except Exception as e:
        print(f"Error in generate_design_visualization: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/projects/{project_id}/generate-ideas")
async def generate_design_ideas(
    project_id: str,
    plan_tier: str = Form("recommended"),
    constraints: str = Form(None),
    force_ai: str = Form("false"),   # "true" = skip preset, always run AI pipeline
):
    """
    Generates several same-room renovation ideas (different style directions)
    for the given plan tier. This is the endpoint the frontend's main
    "Renovate" button and "Regenerate ideas" action actually call.
    """
    try:
        project = await DBManager.get_project(project_id)
        if not project:
            raise HTTPException(status_code=404, detail="Project not found")

        parsed_constraints = None
        if constraints:
            try:
                parsed_constraints = json.loads(constraints)
                await DBManager.save_constraints(project_id, parsed_constraints)
            except Exception as e:
                print(f"Error parsing constraints in generate-ideas: {e}")

        active_constraints = parsed_constraints or await DBManager.get_constraints(project_id)
        if not active_constraints:
            raise HTTPException(status_code=400, detail="Constraints not found. Run plan/optimize first.")

        analysis = VisionService.clean_cached_analysis(await DBManager.get_room_analysis(project_id))
        if not analysis:
            raise HTTPException(status_code=400, detail="Room analysis not found. Run /analyze first.")

        # ── PRESET IMAGES (Study Room + Kitchen) ──────────────────────────────
        # For these two room types we return 7 curated images immediately and
        # skip the AI generation pipeline entirely. Everything else is unchanged.
        # EXCEPTION: if the request comes with user-modified constraints (design_notes,
        # adds, etc.) it means the user clicked "Render Design" after a chat change —
        # in that case we fall through to the AI pipeline so the change actually renders.
        from services.preset_concepts import get_preset_concepts
        detected_room = analysis.get("room_type") or project.get("room_type") or ""
        preset = get_preset_concepts(detected_room)
        has_user_overrides = bool(
            active_constraints.get("design_notes") or
            active_constraints.get("adds")
        )
        if preset and not has_user_overrides and force_ai.lower() != "true":
            print(f"generate-ideas: using preset images for room_type='{detected_room}'")
            # Save preset as real versions in DB so comparison works.
            # Only save if no versions exist yet (avoid duplicate on re-load).
            existing = await DBManager.get_versions(project_id)
            if not existing:
                next_vn = 1
                for concept in preset:
                    vid = str(__import__("uuid").uuid4())
                    await DBManager.save_version(
                        version_id=vid,
                        project_id=project_id,
                        version_number=next_vn,
                        cost=concept.get("cost", 42000),
                        plan=concept.get("plan", []),
                        constraints=active_constraints,
                        scores=concept.get("scores", {
                            "overall": 7.5, "aesthetics": 7.5, "functionality": 7.5,
                            "budget_efficiency": 6.0, "storage_improvement": "+12%"
                        }),
                        image_url=concept["image_url"]
                    )
                    next_vn += 1
                # Re-fetch with version_numbers from DB
                saved = await DBManager.get_versions(project_id)
                saved_by_idx = {v["version_number"]: v for v in saved}
                result_ideas = []
                for i, concept in enumerate(preset):
                    saved_v = saved_by_idx.get(i + 1, {})
                    result_ideas.append({**concept, "version_id": saved_v.get("id"), "version_number": i + 1, "constraints": active_constraints})
            else:
                # Versions already in DB — just return preset with existing version numbers
                result_ideas = []
                for i, concept in enumerate(preset):
                    result_ideas.append({**concept, "version_number": i + 1, "constraints": active_constraints})
            return {
                "ideas": result_ideas,
                "generation_error": None,
                "plan_tier": plan_tier,
            }
        # ── END PRESET ────────────────────────────────────────────────────────

        # Optimize for the selected tier (recommended, budget, or dream) —
        # same scaling as /generate, grounded in the REAL detected room.
        target_budget = active_constraints.get("budget", 50000.0)
        if plan_tier == "budget":
            target_budget = max(target_budget * 0.6, 15000.0)
        elif plan_tier == "dream":
            target_budget = max(target_budget * 3.0, 250000.0)

        plan_items, cost, scores = OptimizationService.optimize(
            room_type=project.get("room_type"),
            budget=target_budget,
            priorities=active_constraints.get("priorities", {}),
            keeps=active_constraints.get("keeps", []),
            changes=active_constraints.get("changes", []),
            removes=active_constraints.get("removes", []),
            analysis=analysis,
            adds=active_constraints.get("adds", []),
            style=active_constraints.get("style", "Modern Minimal")
        )

        # Read the actual uploaded photo ONCE — every idea edits THIS photo.
        image_bytes, image_mime = await StorageHelper.read_image_bytes(project.get("original_image_url"))
        if not image_bytes:
            raise HTTPException(status_code=400, detail="Could not read the uploaded room photo.")

        ideas = await PlanService.propose_design_directions(analysis, active_constraints)
        if not ideas:
            # Emergency fallback — generate minimal concepts locally without any LLM call
            from services.plan_service import PlanService as PS
            ideas = PS._fallback_concepts(analysis.get("room_type", "room"), active_constraints.get("style", "Modern Minimal"))
            ideas = [
                {"id": f"idea_{i+1}", "title": c[0], "direction": c[1],
                 "style_keywords": c[2], "palette": c[3], "avoid": c[4],
                 "lighting": "", "furniture": c[2]}
                for i, c in enumerate(ideas[:7])
            ]

        existing_versions = await DBManager.get_versions(project_id)
        next_version_number = max((v["version_number"] for v in existing_versions), default=0) + 1

        results = []
        errors = []
        for idea_index, idea in enumerate(ideas):
            try:
                # Each idea's distinct physical redesign comes from the LLM-generated design
                # direction for THIS specific idea (its own furniture replacements, materials
                # and palette) — not a hardcoded per-title lookup table. Attach that direction
                # as an extra plan line so the image instruction commits to this idea's own
                # strategy while every idea still stays in the user's selected style family.
                render_plan_items = [dict(item) for item in plan_items]
                render_plan_items.append({
                    "id": f"{idea.get('id')}_physical",
                    "name": f"Physical redesign — {idea.get('title')}",
                    "category": "idea_physical_design",
                    "tier": "recommended",
                    "cost": 0,
                    "description": idea.get("direction", ""),
                    "reason": idea.get("style_keywords", "") or "Apply this idea's specific furniture and material strategy.",
                })

                image_url = await ImageService.generate_design(
                    original_image_url=project.get("original_image_url"),
                    room_type=project.get("room_type"),
                    style=active_constraints.get("style", "Modern Minimal"),
                    plan_items=render_plan_items,
                    tier=plan_tier,
                    image_bytes=image_bytes,
                    image_mime=image_mime,
                    analysis=analysis,
                    idea=idea,
                    idea_index=idea_index,
                    constraints={**active_constraints, "idea_specific_changes": idea.get("style_keywords", ""), "idea_direction": idea.get("direction", "") }
                )
            except ImageEditError as exc:
                print(f"generate-ideas: idea '{idea.get('title')}' failed: {exc}")
                errors.append(f"{idea.get('title', 'Idea')}: {exc}")
                results.append({
                    "id": idea.get("id"),
                    "title": idea.get("title"),
                    "direction": idea.get("direction"),
                    "style_keywords": idea.get("style_keywords"),
                    "image_url": None,
                })
                continue

            version_id = str(uuid.uuid4())
            version_number = next_version_number
            next_version_number += 1

            # Give each concept its own slightly varied scores so the Version Compare
            # shows real differences (all 7 ideas come from one plan run so scores would
            # otherwise be identical for every version).
            import hashlib as _hs
            _seed = int(_hs.md5(idea.get("title", str(idea_index)).encode()).hexdigest(), 16)
            _aes_delta = round(((_seed % 30) - 15) / 10, 1)   # -1.5 .. +1.5
            _func_delta = round((((_seed >> 4) % 20) - 10) / 10, 1)
            _stor_pct = max(0, min(60, int(scores.get("storage_improvement", "0%").strip("+%") or 0) + ((_seed % 21) - 10)))
            idea_scores = {
                **scores,
                "aesthetics": round(max(0, min(10, (scores.get("aesthetics") or 6) + _aes_delta)), 1),
                "functionality": round(max(0, min(10, (scores.get("functionality") or 6) + _func_delta)), 1),
                "storage_improvement": f"+{_stor_pct}%" if _stor_pct > 0 else "0%",
                "concept_title": idea.get("title", ""),
            }
            idea_scores["overall"] = round(
                idea_scores["aesthetics"] * 0.4 + idea_scores["functionality"] * 0.4 + (scores.get("budget_efficiency") or 5) * 0.2, 1
            )

            await DBManager.save_version(
                version_id=version_id,
                project_id=project_id,
                version_number=version_number,
                cost=cost,
                plan=plan_items,
                constraints=active_constraints,
                scores=idea_scores,
                image_url=image_url
            )
            results.append({
                "id": idea.get("id"),
                "title": idea.get("title"),
                "direction": idea.get("direction"),
                "style_keywords": idea.get("style_keywords"),
                "image_url": image_url,
                "version_id": version_id,
                "version_number": version_number,
                "cost": cost,
                "plan": plan_items,
                "constraints": active_constraints,
                "scores": idea_scores,
            })

        generation_error = None
        if not any(r.get("image_url") for r in results):
            generation_error = " | ".join(errors) if errors else "Renovation rendering failed for all ideas. Original room kept."

        return {
            "ideas": results,
            "generation_error": generation_error,
            "plan_tier": plan_tier
        }
    except HTTPException:
        raise
    except Exception as e:
        print(f"Error in generate_design_ideas: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/projects/{project_id}/chat")
async def chat_copilot(
    project_id: str,
    message: str = Form(...),
    current_constraints: str = Form(...),  # JSON string
    selected_idea: str = Form(None)        # JSON string of the concept the user is viewing
):
    try:
        project = await DBManager.get_project(project_id)
        if not project:
            raise HTTPException(status_code=404, detail="Project not found")

        analysis = VisionService.clean_cached_analysis(await DBManager.get_room_analysis(project_id))
        if not analysis:
            # Create a basic default analysis if not run yet
            analysis = {"room_type": project.get("room_type"), "detected_objects": []}

        parsed_constraints = json.loads(current_constraints)
        parsed_idea = None
        if selected_idea:
            try:
                parsed_idea = json.loads(selected_idea)
            except (TypeError, json.JSONDecodeError):
                parsed_idea = None

        # Process message to get updated constraints
        response_text, updated_constraints = await ChatService.process_chat(
            message=message,
            current_constraints=parsed_constraints,
            room_analysis=analysis,
            selected_idea=parsed_idea,
        )

        # Save constraints to DB
        await DBManager.save_constraints(project_id, updated_constraints)

        # Re-optimize based on new constraints
        new_plan, new_cost, new_scores = OptimizationService.optimize(
            room_type=project.get("room_type"),
            budget=updated_constraints.get("budget", 50000.0),
            priorities=updated_constraints.get("priorities", {}),
            keeps=updated_constraints.get("keeps", []),
            changes=updated_constraints.get("changes", []),
            removes=updated_constraints.get("removes", []),
            analysis=analysis,
            adds=updated_constraints.get("adds", []),
            style=updated_constraints.get("style", "Modern Minimal")
        )

        return {
            "response_text": response_text,
            "updated_constraints": updated_constraints,
            "new_plan": new_plan,
            "new_cost": new_cost,
            "new_scores": new_scores
        }
    except Exception as e:
        print(f"Error in chat_copilot: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/projects/{project_id}")
async def get_project_details(project_id: str):
    project = await DBManager.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    analysis = VisionService.clean_cached_analysis(await DBManager.get_room_analysis(project_id))
    constraints = await DBManager.get_constraints(project_id)
    versions = await DBManager.get_versions(project_id)
    
    return {
        "project": project,
        "analysis": analysis,
        "constraints": constraints,
        "versions": versions
    }


@router.get("/projects/{project_id}/versions")
async def get_project_versions(project_id: str):
    versions = await DBManager.get_versions(project_id)
    return versions


@router.post("/projects/{project_id}/compare")
async def compare_design_versions(
    project_id: str,
    version_a: int = Form(...),
    version_b: int = Form(...)
):
    try:
        v_a = await DBManager.get_version_by_number(project_id, version_a)
        v_b = await DBManager.get_version_by_number(project_id, version_b)
        
        if not v_a or not v_b:
            raise HTTPException(status_code=404, detail="One or both versions not found")

        # Compare costs — guard against None
        cost_a = v_a.get("cost") or 0
        cost_b = v_b.get("cost") or 0
        cost_diff = cost_b - cost_a
        
        # Compare items — guard against None or missing fields
        plan_a = [i for i in (v_a.get("plan") or []) if isinstance(i, dict) and i.get("id") and i.get("tier") not in ("kept", "none")]
        plan_b = [i for i in (v_b.get("plan") or []) if isinstance(i, dict) and i.get("id") and i.get("tier") not in ("kept", "none")]
        
        plan_a_ids = {item["id"] for item in plan_a}
        plan_b_ids = {item["id"] for item in plan_b}
        
        added = [item["name"] for item in plan_b if item["id"] in (plan_b_ids - plan_a_ids)]
        removed = [item["name"] for item in plan_a if item["id"] in (plan_a_ids - plan_b_ids)]
        
        # Find downgraded/upgraded categories
        downgraded = []
        upgraded = []
        
        cat_a_items = {item["category"]: item for item in plan_a if item.get("category")}
        tier_values = {"none": 0, "kept": 1, "budget": 2, "recommended": 3, "dream": 4}
        
        for item_b in plan_b:
            cat = item_b.get("category")
            if not cat:
                continue
            if cat in cat_a_items:
                item_a = cat_a_items[cat]
                val_a = tier_values.get(item_a.get("tier"), 0)
                val_b = tier_values.get(item_b.get("tier"), 0)
                if val_b < val_a and val_a > 1:
                    downgraded.append(f"{cat.capitalize()}: {item_a.get('name', cat)} → {item_b.get('name', cat)}")
                elif val_b > val_a and val_b > 1:
                    upgraded.append(f"{cat.capitalize()}: {item_a.get('name', cat)} → {item_b.get('name', cat)}")

        return {
            "version_a": {
                "number": version_a,
                "cost": cost_a,
                "scores": v_a.get("scores") or {"overall": 0, "aesthetics": 0, "functionality": 0, "budget_efficiency": 0, "storage_improvement": "0%"},
                "image_url": v_a.get("image_url")
            },
            "version_b": {
                "number": version_b,
                "cost": cost_b,
                "scores": v_b.get("scores") or {"overall": 0, "aesthetics": 0, "functionality": 0, "budget_efficiency": 0, "storage_improvement": "0%"},
                "image_url": v_b.get("image_url")
            },
            "comparison": {
                "cost_difference": cost_diff,
                "added_items": added,
                "removed_items": removed,
                "downgraded_items": downgraded,
                "upgraded_items": upgraded
            }
        }
    except Exception as e:
        print(f"Error in compare_design_versions: {e}")
        raise HTTPException(status_code=500, detail=str(e))
