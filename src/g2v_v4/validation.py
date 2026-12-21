"""Shared V4 parameter and strict kinematic feasibility gates."""
from __future__ import annotations

import math
from typing import Any, Dict

from src.scenario.feasibility import evaluate_cut_in_feasibility


def validate_candidate(candidate: Any, config: Dict[str, Any]) -> Dict[str, Any]:
    reasons = []
    scenario_config = config["scenario"]
    for field, interval in scenario_config["bounds"].items():
        value = getattr(candidate, field, None)
        try:
            numeric = float(value)
            low, high = (float(item) for item in interval)
        except (TypeError, ValueError, OverflowError):
            reasons.append("{}_is_not_numeric".format(field))
            continue
        if not math.isfinite(numeric):
            reasons.append("{}_is_not_finite".format(field))
        elif numeric < low or numeric > high:
            reasons.append("{}_outside_configured_bounds".format(field))
    for field in ("ego_lane", "npc_lane"):
        if getattr(candidate, field, None) != scenario_config[field]:
            reasons.append("{}_configuration_mismatch".format(field))
    for field in ("weather", "traffic_density"):
        if getattr(candidate, field, None) not in scenario_config[field]:
            reasons.append("{}_outside_configured_values".format(field))

    kinematic = evaluate_cut_in_feasibility(candidate)
    if not kinematic["feasible"]:
        reasons.append(kinematic["rejection_reason"])
    return {
        "feasible": not reasons,
        "kinematic_feasibility": kinematic,
        "predicted_gap_at_cut_in_m": kinematic["predicted_gap_at_cut_in_m"],
        "rejection_reason": "; ".join(reasons) if reasons else None,
    }
