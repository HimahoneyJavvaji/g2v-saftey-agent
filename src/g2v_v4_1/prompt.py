"""Versioned, feasibility-aware V4.1 scenario generation prompts."""
from __future__ import annotations

import json
from typing import Any, Dict, Optional


PROMPT_VERSION = "g2v_v4_1_prompt_v2"

PARAMETER_FIELDS = (
    "ego_speed_kmh",
    "npc_speed_kmh",
    "initial_distance_m",
    "cut_in_time_s",
)

FEEDBACK_FIELDS = (
    "maneuver_status",
    "maneuver_completed",
    "collision_detected",
    "critical_ttc_detected",
    "distance_violation_detected",
    "safety_verification_pass",
    "feedback_outcome",
    "simulation_completed",
    "verification_valid",
    "min_ttc_s",
    "min_cut_in_ttc_s",
    "min_distance_m",
    "closing_speed_mps",
    "max_closing_speed_mps",
    "failure_reason",
    "scenario_parameters",
    "adaptation_intent",
    "recommended_dimension",
    "recommended_direction",
    "rationale",
)

VERIFICATION_FIELDS = (
    "valid",
    "simulation_completed",
    "collision",
    "min_ttc_s",
    "min_distance_m",
    "max_closing_speed_mps",
    "min_cut_in_ttc_s",
    "cut_in_completed",
    "maneuver_status",
)


def _project_fields(value: Any, fields: tuple) -> Optional[Dict[str, Any]]:
    if not isinstance(value, dict):
        return None
    return {key: value[key] for key in fields if key in value}


def _compact_history(history: Optional[list]) -> list:
    compact = []
    for row in history or []:
        if not isinstance(row, dict):
            continue
        compact.append({
            "parameters": row.get("parameters"),
            "verification": _project_fields(
                row.get("verification"), VERIFICATION_FIELDS
            ),
            "structured_feedback": _project_fields(
                row.get("structured_feedback"), FEEDBACK_FIELDS
            ),
            "attempt_status": row.get("attempt_status"),
        })
    return compact


def build_generation_prompt(
    config: Dict[str, Any],
    master_seed: int,
    candidate_index: int,
    candidate_limit: int,
    feedback: Optional[Dict[str, Any]] = None,
    previous: Optional[Dict[str, Any]] = None,
    history: Optional[list] = None,
    retry_rejection: Optional[Dict[str, Any]] = None,
) -> str:
    scenario_config = config["scenario"]
    bounds = {
        "numeric_bounds": scenario_config["bounds"],
        "ego_lane": scenario_config["ego_lane"],
        "npc_lane": scenario_config["npc_lane"],
        "traffic_density": scenario_config["traffic_density"],
        "weather": scenario_config["weather"],
    }
    context = {
        "previous_scenario": previous,
        "structured_feedback": _project_fields(feedback, FEEDBACK_FIELDS),
        "recent_history": _compact_history(history),
    }
    prompt = [
        "Generate exactly one cut-in scenario as a single strict JSON object.",
        "Do not return markdown, explanations, comments, or CARLA measurements.",
        "Return scenario parameters only. Do not include or generate scenario_id; "
        "V4.1 assigns it deterministically after validation.",
        "Required scenario fields: scenario_type, ego_speed_kmh, npc_speed_kmh, "
        "initial_distance_m, ego_lane, npc_lane, cut_in_time_s, traffic_density, "
        "weather, simulation_duration_s.",
        'The exact, case-sensitive scenario_type value is "cut_in".',
        'Example shape: {"scenario_type":"cut_in","ego_speed_kmh":40,'
        '"npc_speed_kmh":30,"initial_distance_m":20,"ego_lane":1,'
        '"npc_lane":2,"cut_in_time_s":4,"traffic_density":"low",'
        '"weather":"clear","simulation_duration_s":15}.',
        "Respect all configured bounds and categorical values below.",
        "Do not copy the previous scenario unchanged. Apply explicit feedback only "
        "when the target maneuver completed; otherwise explore without treating "
        "incomplete execution as a safe target-maneuver example.",
        "STRICT JOINT FEASIBILITY GATE:",
        "gap_at_cut_in = initial_distance_m + "
        "((npc_speed_kmh - ego_speed_kmh) / 3.6) * cut_in_time_s",
        "Require gap_at_cut_in > 2.0 m (strictly greater; equality is rejected).",
        "Equivalent constraint: initial_distance_m > "
        "2.0 - ((npc_speed_kmh - ego_speed_kmh) / 3.6) * cut_in_time_s.",
        "Any candidate outside schema/configuration bounds or failing this gap "
        "constraint is rejected. Do not try to repair or relabel a rejected candidate.",
        "Configuration bounds and categories:",
        json.dumps(bounds, sort_keys=True, indent=2, allow_nan=False),
        "Generation context:",
        json.dumps(
            {
                "master_seed": int(master_seed),
                "candidate_index": int(candidate_index),
                "candidate_limit": int(candidate_limit),
                "previous": context["previous_scenario"],
                "feedback": context["structured_feedback"],
                "recent_history": context["recent_history"],
            },
            sort_keys=True,
            indent=2,
            allow_nan=False,
        ),
    ]
    if retry_rejection is not None:
        rejected = retry_rejection.get("parsed_candidate")
        relevant = _project_fields(
            rejected,
            PARAMETER_FIELDS + (
                "scenario_type",
                "ego_lane",
                "npc_lane",
                "traffic_density",
                "weather",
                "simulation_duration_s",
            ),
        )
        gap = retry_rejection.get("computed_gap_at_cut_in_m")
        prompt.extend([
            "RETRY DIAGNOSTIC:",
            "The previous response was rejected. Generate a new candidate; do not "
            "silently modify the previous response or claim it was accepted.",
            'Return scenario_type exactly as "cut_in".',
            "Exact rejection reason: {}".format(
                retry_rejection.get("rejection_reason", "unspecified rejection")
            ),
            "Previous candidate's computed gap (if computable): {}".format(
                "unavailable" if gap is None else "{} m".format(gap)
            ),
            "Previous candidate parameter values actually present in its response: {}".format(
                json.dumps(relevant, sort_keys=True, allow_nan=False)
                if relevant is not None else "unavailable; do not infer missing values"
            ),
        ])
    return "\n\n".join(prompt)
