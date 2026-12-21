"""Shared-constraint and V4.1-specific strict candidate gates."""
from __future__ import annotations

import math
from typing import Any, Dict

from src.scenario.feasibility import evaluate_cut_in_feasibility

from .config import validate_config


def validate_candidate(candidate: Any, config: Dict[str, Any]) -> Dict[str, Any]:
    validate_config(config)
    scenario_config = config["scenario"]
    reasons = []
    for field, interval in scenario_config["bounds"].items():
        value = candidate.get(field) if isinstance(candidate, dict) else getattr(candidate, field, None)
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
        value = candidate.get(field) if isinstance(candidate, dict) else getattr(candidate, field, None)
        if value != scenario_config[field]:
            reasons.append("{}_configuration_mismatch".format(field))
    for field in ("weather", "traffic_density"):
        value = candidate.get(field) if isinstance(candidate, dict) else getattr(candidate, field, None)
        if value not in scenario_config[field]:
            reasons.append("{}_outside_configured_values".format(field))

    kinematic = evaluate_cut_in_feasibility(candidate)
    if not kinematic["feasible"]:
        reasons.append(kinematic["rejection_reason"])
    return {
        "feasible": not reasons,
        "kinematic_feasibility": kinematic,
        "feasibility_inputs": dict(kinematic["scenario_parameters"]),
        "predicted_gap_at_cut_in_m": kinematic["predicted_gap_at_cut_in_m"],
        "rejection_reason": "; ".join(reasons) if reasons else None,
    }
