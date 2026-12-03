from math import prod


def _plan_service():
    """Lazy import so a circular import between plan_service and optimization_service
    can never crash the server at startup."""
    from services.plan_service import PlanService
    return PlanService


class OptimizationService:
    """Budget-constrained selection over detected-object options. Not a room-type catalog."""

    @classmethod
    async def optimize_with_planner(cls, room_type, constraints, analysis, three_plans: bool = False):
        item_options = await _plan_service().propose_item_options(analysis or {}, constraints or {})
        kwargs = dict(
            room_type=room_type,
            budget=(constraints or {}).get("budget", 50000.0),
            priorities=(constraints or {}).get("priorities", {}),
            keeps=(constraints or {}).get("keeps", []),
            changes=(constraints or {}).get("changes", []),
            removes=(constraints or {}).get("removes", []),
            analysis=analysis,
            adds=(constraints or {}).get("adds", []),
            item_options=item_options,
            style=(constraints or {}).get("style", "Modern Minimal"),
        )
        if three_plans:
            return cls.generate_three_plans(**kwargs), item_options
        return cls.optimize(**kwargs), item_options

    # Above this many tier combinations the exhaustive search is too slow; use the greedy path.
    MAX_EXHAUSTIVE_COMBOS = 300_000

    @classmethod
    def get_catalog_for_room(cls, room_type: str) -> dict:
        # Kept for chat-service compatibility: categories are not room-hardcoded.
        return {}

    @classmethod
    def _default_item_options(cls, room_type, analysis, adds, keeps, changes, removes, style) -> list:
        return _plan_service()._local_item_options(
            analysis or {"room_type": room_type, "actionable_objects": []},
            {
                "style": style,
                "adds": adds or [],
                "keeps": keeps or [],
                "changes": changes or [],
                "removes": removes or [],
            },
            (analysis or {}).get("actionable_objects") or [],
            adds or [],
            [str(x).lower() for x in (keeps or [])],
            [str(x).lower() for x in (changes or [])],
            [str(x).lower() for x in (removes or [])],
            style,
        )

    @classmethod
    def optimize(
        cls,
        room_type: str,
        budget: float,
        priorities: dict,
        keeps: list,
        changes: list,
        removes: list,
        analysis: dict | None = None,
        adds: list | None = None,
        item_options: list | None = None,
        style: str | None = None,
    ):
        style = style or "Modern Minimal"
        priorities = priorities or {}
        if item_options is None:
            item_options = cls._default_item_options(room_type, analysis, adds, keeps, changes, removes, style)

        categories = [opt["category"] for opt in item_options]
        # Make sure every tier knows its category (plan_items / explain_budget_change rely on it).
        options_per_category = {
            opt["category"]: [
                {**t, "category": t.get("category", opt["category"])} for t in (opt.get("tiers") or [])
            ]
            for opt in item_options
        }

        w_aes = priorities.get("aesthetics", 0.5)
        w_stor = priorities.get("storage", 0.5)
        w_func = priorities.get("functionality", 0.5)
        total_w = w_aes + w_stor + w_func
        if total_w > 0:
            w_aes, w_stor, w_func = w_aes / total_w, w_stor / total_w, w_func / total_w
        else:
            w_aes, w_stor, w_func = 0.33, 0.33, 0.33

        best_selection = None
        best_score = -1.0
        best_cost = 0

        def _value(t):
            return (
                w_aes * t.get("aesthetics", 0)
                + w_stor * t.get("storage", 0)
                + w_func * t.get("functionality", 0)
            )

        def search(idx, current_selection, current_cost):
            nonlocal best_selection, best_score, best_cost
            if current_cost > budget:
                return
            if idx == len(categories):
                if not current_selection:
                    return
                utility_score = sum(_value(item) for item in current_selection)
                if utility_score > best_score or (utility_score == best_score and current_cost < best_cost):
                    best_score = utility_score
                    best_selection = list(current_selection)
                    best_cost = current_cost
                return
            cat = categories[idx]
            opts = options_per_category.get(cat) or []
            if not opts:
                search(idx + 1, current_selection, current_cost)
                return
            for opt in opts:
                current_selection.append(opt)
                search(idx + 1, current_selection, current_cost + int(opt.get("cost") or 0))
                current_selection.pop()

        combos = prod(max(len(options_per_category.get(c) or []), 1) for c in categories) if categories else 1

        if len(categories) <= 10 and combos <= cls.MAX_EXHAUSTIVE_COMBOS:
            # Exhaustive branch-and-bound. The `current_cost > budget` prune guarantees the
            # returned selection never exceeds the budget.
            search(0, [], 0)
        else:
            # Budget-respecting greedy for many categories: start from the cheapest tier per
            # category (a free kept/none tier where the object allows it), then spend the
            # remaining budget upgrading whichever categories give the best aesthetics +
            # storage + functionality gain per rupee.
            selection = {}
            for cat in categories:
                opts = options_per_category.get(cat) or []
                if not opts:
                    continue
                free = next((t for t in opts if t.get("tier") in ("kept", "none")), None)
                selection[cat] = free or min(opts, key=lambda t: int(t.get("cost") or 0))
            current_cost = sum(int(t.get("cost") or 0) for t in selection.values())

            # If even the cheapest-of-everything baseline exceeds the budget, drop the
            # lowest-value OPTIONAL items (auto-added furnishings, or objects that can be left
            # as-is) until it fits. A user-forced change (no free tier, not an add) is never
            # dropped; if only those remain, the small unavoidable overflow is reported honestly.
            while current_cost > budget:
                droppable = []
                for cat in categories:
                    cur = selection.get(cat)
                    if cur is None or cur.get("tier") in ("kept", "none"):
                        continue
                    opts = options_per_category.get(cat) or []
                    free = next((t for t in opts if t.get("tier") in ("kept", "none")), None)
                    if free is not None:
                        droppable.append((cat, "free", free, _value(cur)))
                    elif str(cat).startswith("add_"):
                        droppable.append((cat, "remove", None, _value(cur)))
                if not droppable:
                    break
                cat, action, free, _ = min(droppable, key=lambda d: d[3])
                current_cost -= int(selection[cat].get("cost") or 0)
                if action == "free":
                    selection[cat] = free
                else:
                    del selection[cat]

            improved = True
            while improved:
                improved = False
                best_gain = 0.0
                best_swap = None
                for cat in categories:
                    opts = options_per_category.get(cat) or []
                    cur = selection.get(cat)
                    if not opts or cur is None:
                        continue
                    cur_cost = int(cur.get("cost") or 0)
                    cur_val = _value(cur)
                    for opt in opts:
                        extra = int(opt.get("cost") or 0) - cur_cost
                        if extra <= 0 or current_cost + extra > budget:
                            continue
                        gain = (_value(opt) - cur_val) / extra
                        if gain > best_gain:
                            best_gain = gain
                            best_swap = (cat, opt, extra)
                if best_swap:
                    cat, opt, extra = best_swap
                    selection[cat] = opt
                    current_cost += extra
                    improved = True

            best_selection = list(selection.values())
            best_cost = current_cost
            best_score = sum(_value(item) for item in best_selection) if best_selection else 0

        if not best_selection:
            # Nothing fit the budget: keep everything that is free, and add the cheapest
            # options only while money remains.
            best_selection = []
            best_cost = 0
            for cat in categories:
                tiers = options_per_category.get(cat) or []
                kept = next((t for t in tiers if t.get("tier") in ("kept", "none")), None)
                if kept:
                    best_selection.append(kept)
                elif tiers:
                    cheapest = min(tiers, key=lambda t: int(t.get("cost") or 0))
                    if int(cheapest.get("cost") or 0) <= budget - best_cost:
                        best_selection.append(cheapest)
                        best_cost += int(cheapest.get("cost") or 0)
            best_score = sum(_value(item) for item in best_selection) if best_selection else 0

        n = max(len(best_selection), 1)
        aes_score = round(sum(item.get("aesthetics", 0) for item in best_selection) / n, 1)
        func_score = round(sum(item.get("functionality", 0) for item in best_selection) / n, 1)
        initial_storage = 4.0
        final_storage_rating = sum(item.get("storage", 0) for item in best_selection) / n
        storage_improvement_pct = int(((final_storage_rating - initial_storage) / max(initial_storage, 1)) * 100)
        storage_improvement_pct = max(0, min(storage_improvement_pct, 100))
        spent_ratio = best_cost / max(budget, 1)
        budget_efficiency = round(max(0.0, min(10.0, 10.0 - (spent_ratio * 4.0))), 1)
        overall_score = round((aes_score * 0.4) + (func_score * 0.4) + (budget_efficiency * 0.2), 1)

        scores = {
            "overall": overall_score,
            "aesthetics": aes_score,
            "functionality": func_score,
            "budget_efficiency": budget_efficiency,
            "storage_improvement": f"+{storage_improvement_pct}%" if storage_improvement_pct > 0 else "0%",
        }

        reason_by_cat = {opt["category"]: opt.get("reason", "") for opt in item_options}
        priority_by_cat = {opt["category"]: opt.get("priority", "good") for opt in item_options}

        plan_items = []
        for item in best_selection:
            category = item.get("category")
            selected = {**item, "reason": reason_by_cat.get(category, item.get("description", "")), "selected": True}
            action = next((opt.get("action") for opt in item_options if opt.get("category") == category), "")
            if item.get("tier") == "none":
                selected["priority_group"] = "PRESERVED"
                selected["decision"] = "REMOVE"
            elif item.get("tier") == "kept":
                selected["priority_group"] = "PRESERVED"
                selected["decision"] = "KEEP"
            elif action == "add" or str(category).startswith("add_"):
                selected["priority_group"] = "GOOD TO HAVE"
                selected["decision"] = "ADD"
            elif item.get("tier") == "budget":
                selected["priority_group"] = "MUST HAVE"
                selected["decision"] = "DOWNGRADE"
            elif priority_by_cat.get(category) == "must" or item.get("tier") == "recommended":
                selected["priority_group"] = "MUST HAVE" if item.get("tier") != "dream" else "OPTIONAL"
                selected["decision"] = "REPLACE"
            elif item.get("tier") == "dream":
                selected["priority_group"] = "OPTIONAL"
                selected["decision"] = "REPLACE"
            else:
                selected["priority_group"] = "GOOD TO HAVE"
                selected["decision"] = "REPLACE"
            plan_items.append(selected)

        return plan_items, best_cost, scores

    @staticmethod
    def _restrict_tiers(item_options: list, allowed_tiers: set) -> list:
        """Return a copy of item_options whose tier lists keep only the allowed tier(s),
        always preserving free 'kept'/'none' tiers so keeps/removes still apply. If an option
        has none of the allowed tiers, fall back to its cheapest tier so the category is never
        silently dropped from the plan."""
        restricted = []
        for opt in item_options or []:
            tiers = opt.get("tiers") or []
            filtered = [
                t for t in tiers
                if t.get("tier") in allowed_tiers or t.get("tier") in ("kept", "none")
            ]
            if not filtered and tiers:
                filtered = [min(tiers, key=lambda t: int(t.get("cost") or 0))]
            new_opt = dict(opt)
            new_opt["tiers"] = filtered
            restricted.append(new_opt)
        return restricted

    @classmethod
    def generate_three_plans(
        cls,
        room_type: str,
        budget: float,
        priorities: dict,
        keeps: list,
        changes: list,
        removes: list,
        analysis: dict | None = None,
        adds: list | None = None,
        item_options: list | None = None,
        style: str | None = None,
    ):
        style = style or "Modern Minimal"
        if item_options is None:
            item_options = cls._default_item_options(room_type, analysis, adds, keeps, changes, removes, style)

        rec_items, rec_cost, rec_scores = cls.optimize(
            room_type, budget, priorities, keeps, changes, removes, analysis, adds, item_options, style
        )

        budget_limit = max(budget * 0.6, 8000.0)
        budget_options = cls._restrict_tiers(item_options, {"budget"})
        b_items, b_cost, b_scores = cls.optimize(
            room_type, budget_limit, priorities, keeps, changes, removes, analysis, adds, budget_options, style
        )

        dream_limit = max(budget * 3.0, 250000.0)
        dream_priorities = {k: max(v, 0.8) for k, v in (priorities or {}).items()}
        dream_options = cls._restrict_tiers(item_options, {"dream"})
        d_items, d_cost, d_scores = cls.optimize(
            room_type, dream_limit, dream_priorities, keeps, changes, removes, analysis, adds, dream_options, style
        )
        return {
            "budget": {"name": "Budget Plan", "cost": b_cost, "scores": b_scores, "items": b_items},
            "recommended": {"name": "Recommended Plan", "cost": rec_cost, "scores": rec_scores, "items": rec_items},
            "dream": {"name": "Dream Plan", "cost": d_cost, "scores": d_scores, "items": d_items},
        }

    @classmethod
    def explain_budget_change(cls, old_plan: list, old_cost: float, new_plan: list, new_cost: float) -> dict:
        old_by_cat = {item.get("category"): item for item in old_plan or []}
        new_by_cat = {item.get("category"): item for item in new_plan or []}
        what_changed = []
        tier_values = {"none": 0, "kept": 1, "budget": 2, "recommended": 3, "dream": 4}

        for cat, new_item in new_by_cat.items():
            old_item = old_by_cat.get(cat)
            if not old_item:
                cost = new_item.get("cost", 0)
                what_changed.append({
                    "item": new_item.get("name"),
                    "change": "added",
                    "reason": f"Added {new_item.get('name')} costing ₹{cost:,} to fit the updated budget and priorities.",
                    "old_cost": 0,
                    "new_cost": cost,
                })
                continue
            if new_item.get("id") == old_item.get("id"):
                continue
            new_val = tier_values.get(new_item.get("tier"), 0)
            old_val = tier_values.get(old_item.get("tier"), 0)

            old_cost_val = old_item.get("cost", 0)
            new_cost_val = new_item.get("cost", 0)

            if new_val < old_val:
                change = "removed" if new_item.get("tier") in ("none", "kept") and old_val > 1 else "downgraded"
                if change == "downgraded":
                    savings = old_cost_val - new_cost_val
                    reason = f"Downgraded from {old_item.get('name')} to {new_item.get('name')} to save ₹{savings:,} and stay within the lower budget."
                else:
                    savings = old_cost_val
                    reason = f"Removed {old_item.get('name')} to save ₹{savings:,} to keep the plan inside the new budget limit."
            elif new_val > old_val:
                change = "upgraded"
                extra = new_cost_val - old_cost_val
                reason = f"Upgraded from {old_item.get('name')} to {new_item.get('name')} (additional ₹{extra:,}) because the increased budget allowed higher-quality finishes."
            else:
                change = "changed"
                reason = new_item.get("reason") or "Selection updated for the new budget."

            what_changed.append({
                "item": cat,
                "change": change,
                "reason": reason,
                "old_name": old_item.get("name"),
                "new_name": new_item.get("name"),
                "old_cost": old_cost_val,
                "new_cost": new_cost_val,
            })

        for cat, old_item in old_by_cat.items():
            if cat not in new_by_cat:
                cost = old_item.get("cost", 0)
                what_changed.append({
                    "item": old_item.get("name"),
                    "change": "removed",
                    "reason": f"Removed {old_item.get('name')} completely to save ₹{cost:,} since it no longer fits the budget.",
                    "old_cost": cost,
                    "new_cost": 0,
                })

        saved = old_cost - new_cost
        return {
            "previous_cost": old_cost,
            "new_cost": new_cost,
            "saved_amount": saved,
            "what_changed": what_changed,
            "removed": [c["item"] for c in what_changed if c["change"] == "removed"],
            "added": [c["item"] for c in what_changed if c["change"] == "added"],
            "downgraded": [
                {
                    "category": c["item"],
                    "old_name": c.get("old_name"),
                    "new_name": c.get("new_name"),
                    "old_cost": c.get("old_cost"),
                    "new_cost": c.get("new_cost"),
                    "reason": c.get("reason"),
                }
                for c in what_changed if c["change"] == "downgraded"
            ],
            "preserved": [
                item.get("name")
                for cat, item in new_by_cat.items()
                if cat in old_by_cat and item.get("id") == old_by_cat[cat].get("id")
            ],
            "kept": [
                item.get("name")
                for item in (new_plan or [])
                if item.get("decision") == "KEEP" or item.get("tier") == "kept"
            ],
            "replaced": [
                item.get("name")
                for item in (new_plan or [])
                if item.get("decision") == "REPLACE"
            ],
            "decisions": [
                {
                    "name": item.get("name"),
                    "category": item.get("category"),
                    "decision": item.get("decision") or (
                        "KEEP" if item.get("tier") == "kept"
                        else "REMOVE" if item.get("tier") == "none"
                        else "ADD" if str(item.get("category") or "").startswith("add_")
                        else "DOWNGRADE" if item.get("tier") == "budget"
                        else "REPLACE"
                    ),
                    "reason": item.get("reason") or item.get("description") or "",
                    "cost": item.get("cost", 0),
                    "tier": item.get("tier"),
                }
                for item in (new_plan or [])
            ],
        }