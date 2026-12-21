"""Shared, method-independent scenario feasibility rules."""
from __future__ import annotations

import math
from typing import Any, Dict


MIN_CUT_IN_GAP_M = 2.0
CANDIDATE_PROPOSALS_PER_ATTEMPT = 3


def _scenario_value(scenario: Any, name: str) -> Any:
    if isinstance(scenario, dict):
        return scenario.get(name)
    return getattr(scenario, name, None)


def predicted_cut_in_gap_m(
    initial_distance_m: float,
    ego_speed_kmh: float,
    npc_speed_kmh: float,
    cut_in_time_s: float,
) -> float:
    """Estimate longitudinal NPC-to-ego gap at cut-in under constant speeds."""
    return float(initial_distance_m) + (
        (float(npc_speed_kmh) - float(ego_speed_kmh)) / 3.6
    ) * float(cut_in_time_s)


def evaluate_cut_in_feasibility(scenario: Any) -> Dict[str, Any]:
    """Return the common kinematic feasibility decision and auditable inputs."""
    parameters = {
        name: _scenario_value(scenario, name)
        for name in (
            "ego_speed_kmh",
            "npc_speed_kmh",
            "initial_distance_m",
            "cut_in_time_s",
        )
    }
    try:
        numeric = {
            name: float(value)
            for name, value in parameters.items()
        }
        if not all(math.isfinite(value) for value in numeric.values()):
            raise ValueError("Kinematic parameters must be finite")
        gap = predicted_cut_in_gap_m(
            numeric["initial_distance_m"],
            numeric["ego_speed_kmh"],
            numeric["npc_speed_kmh"],
            numeric["cut_in_time_s"],
        )
        if not math.isfinite(gap):
            raise ValueError("Predicted cut-in gap must be finite")
    except (TypeError, ValueError, OverflowError) as error:
        return {
            "feasible": False,
            "scenario_parameters": parameters,
            "predicted_gap_at_cut_in_m": None,
            "minimum_required_gap_m": MIN_CUT_IN_GAP_M,
            "rejection_reason": "Cannot evaluate cut-in gap: {}".format(error),
        }

    feasible = gap > MIN_CUT_IN_GAP_M
    return {
        "feasible": feasible,
        "scenario_parameters": parameters,
        "predicted_gap_at_cut_in_m": gap,
        "minimum_required_gap_m": MIN_CUT_IN_GAP_M,
        "rejection_reason": (
            None
            if feasible
            else (
                "Predicted cut-in gap {:.6f} m must be greater than {:.1f} m"
                .format(gap, MIN_CUT_IN_GAP_M)
            )
        ),
    }
