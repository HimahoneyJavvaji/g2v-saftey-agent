"""Deterministic bounded adaptations guided by structured verification."""
from __future__ import annotations

import hashlib
import json
from typing import Any, Dict, List

from src.scenario.schema import CutInScenario
from .validation import validate_candidate


def bounded_adaptations(
    previous: CutInScenario,
    feedback: Dict[str, Any],
    config: Dict[str, Any],
    limit: int,
    seed: int,
) -> List[Dict[str, Any]]:
    if limit <= 0 or feedback.get("outcome") in {"invalid", "unknown_ttc"}:
        return []
    dimension = feedback.get("recommended_dimension")
    direction = feedback.get("recommended_direction")
    if dimension not in CutInScenario.model_fields or direction not in {"increase", "decrease"}:
        return []

    bounds = config["scenario"]["bounds"]
    low, high = (float(value) for value in bounds[dimension])
    if high <= low:
        return []
    state_step = config["g2v_v4"]["adaptation_step_fraction_by_outcome"].get(
        feedback["outcome"]
    )
    if state_step is None:
        return []
    multipliers = (1.0, 0.5, 1.5, 2.0)
    base = float(state_step)
    sign = 1.0 if direction == "increase" else -1.0
    candidates = []
    seen = set()
    old = previous.model_dump()

    for index in range(min(limit, len(multipliers))):
        data = dict(old)
        value = float(data[dimension]) + sign * (high - low) * base * multipliers[index]
        data[dimension] = max(low, min(high, value))
        if data[dimension] == old[dimension]:
            continue
        stable_payload = {
            "seed": int(seed),
            "index": index,
            "parameters": {
                field: data[field]
                for field in (
                    "ego_speed_kmh",
                    "npc_speed_kmh",
                    "initial_distance_m",
                    "cut_in_time_s",
                )
            },
        }
        stable_id = hashlib.sha256(
            json.dumps(stable_payload, sort_keys=True).encode("utf-8")
        ).hexdigest()[:16]
        data["scenario_id"] = "g2v4-fallback-{}".format(stable_id)
        try:
            candidate = CutInScenario(**data)
        except (TypeError, ValueError) as error:
            candidates.append({
                "candidate": None,
                "status": "rejected_schema",
                "reason": str(error),
                "dimension": dimension,
                "direction": direction,
            })
            continue

        decision = validate_candidate(candidate, config)
        vector = tuple(
            round(float(getattr(candidate, field)), 9)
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
        if not decision["feasible"]:
            candidates.append({
                "candidate": candidate,
                "status": "rejected_infeasible",
                "reason": decision["rejection_reason"],
                "predicted_gap_at_cut_in_m": decision["predicted_gap_at_cut_in_m"],
                "dimension": dimension,
                "direction": direction,
            })
            continue
        candidates.append({
            "candidate": candidate,
            "status": "accepted_feasible",
            "reason": feedback["rationale"],
            "predicted_gap_at_cut_in_m": decision["predicted_gap_at_cut_in_m"],
            "dimension": dimension,
            "direction": direction,
            "deterministic_seed": int(seed),
        })
    return candidates
