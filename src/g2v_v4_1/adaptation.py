"""Deterministic bounded fallback mutations with per-candidate feasibility gates."""
from __future__ import annotations

from typing import Any, Dict, List

from src.scenario.schema import CutInScenario

from .config import validate_config
from .ids import deterministic_scenario_id
from .validation import validate_candidate


def bounded_mutations(
    previous: CutInScenario,
    feedback: Dict[str, Any],
    config: Dict[str, Any],
    limit: int,
    master_seed: int,
) -> List[Dict[str, Any]]:
    validate_config(config)
    if limit <= 0 or feedback.get("feedback_outcome") in {
        "maneuver_incomplete", "unknown"
    }:
        return []
    dimension = feedback.get("recommended_dimension")
    direction = feedback.get("recommended_direction")
    if dimension not in CutInScenario.model_fields or direction not in {"increase", "decrease"}:
        return []
    bounds = config["scenario"]["bounds"]
    low, high = (float(value) for value in bounds[dimension])
    if high <= low:
        return []
    steps = config["g2v_v4_1"]["adaptation_step_fraction_by_outcome"]
    base = steps.get(feedback.get("feedback_outcome"))
    if base is None:
        return []

    multipliers = (1.0, 0.5, 1.5, 2.0)
    old = previous.model_dump()
    seen = set()
    rows = []
    for index in range(min(limit, len(multipliers))):
        data = dict(old)
        sign = 1.0 if direction == "increase" else -1.0
        value = float(data[dimension]) + sign * (high - low) * float(base) * multipliers[index]
        data[dimension] = max(low, min(high, value))
        if data[dimension] == old[dimension]:
            continue
        vector = tuple(
            round(float(data[field]), 9)
            for field in (
                "ego_speed_kmh",
                "npc_speed_kmh",
                "initial_distance_m",
                "cut_in_time_s",
            )
        )
        if vector in seen:
            continue
        seen.add(vector)
        data["scenario_id"] = deterministic_scenario_id(
            master_seed, index, 0, data
        )
        try:
            candidate = CutInScenario(**data)
        except (TypeError, ValueError) as error:
            rows.append({
                "candidate": None,
                "candidate_index": index,
                "status": "rejected_schema",
                "rejection_reason": str(error),
            })
            continue
        decision = validate_candidate(candidate, config)
        if not decision["feasible"]:
            rows.append({
                "candidate": candidate,
                "candidate_index": index,
                "status": "rejected_infeasible",
                "rejection_reason": decision["rejection_reason"],
                "feasibility_inputs": decision["feasibility_inputs"],
                "computed_gap_at_cut_in_m": decision[
                    "predicted_gap_at_cut_in_m"
                ],
            })
            continue
        rows.append({
            "candidate": candidate,
            "candidate_index": index,
            "status": "accepted_feasible",
            "rejection_reason": None,
            "feasibility_inputs": decision["feasibility_inputs"],
            "computed_gap_at_cut_in_m": decision[
                "predicted_gap_at_cut_in_m"
            ],
            "deterministic_seed": int(master_seed),
        })
    return rows


def accepted_mutations(rows: List[Dict[str, Any]]) -> List[CutInScenario]:
    return [
        row["candidate"]
        for row in rows
        if row.get("status") == "accepted_feasible"
        and isinstance(row.get("candidate"), CutInScenario)
    ]
