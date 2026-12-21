"""Prompts that separate candidate generation from measured simulation data."""
from __future__ import annotations

import json
from typing import Any, Dict, List, Optional


_FEEDBACK_FIELDS = (
    "valid",
    "simulation_completed",
    "collision",
    "min_ttc_s",
    "min_ttc_metric",
    "min_distance_m",
    "min_cut_in_ttc_s",
    "cut_in_ttc_status",
    "cut_in_ttc_reason",
    "max_closing_speed_mps",
    "estimated_reaction_distance_m",
    "risk_level",
    "primary_issue",
    "ttc_status",
    "ttc_reason",
    "min_bounding_box_clearance_m",
    "bounding_box_clearance_status",
    "cut_in_completed",
    "lane_transition_status",
)
_SCENARIO_FIELDS = (
    "scenario_id",
    "scenario_type",
    "ego_speed_kmh",
    "npc_speed_kmh",
    "initial_distance_m",
    "ego_lane",
    "npc_lane",
    "cut_in_time_s",
    "traffic_density",
    "weather",
    "simulation_duration_s",
)


def _compact_history(
    history: Optional[List[Dict[str, Any]]]
) -> List[Dict[str, Any]]:
    compact = []
    for record in history or []:
        parameters = record.get("parameters", {})
        compact.append(
            {
                "parameters": {
                    key: parameters[key]
                    for key in _SCENARIO_FIELDS
                    if key in parameters
                },
                "verification": {
                    key: record[key]
                    for key in _FEEDBACK_FIELDS
                    if key in record
                },
                "attempt_status": record.get("attempt_status"),
            }
        )
    return compact


def scenario_prompt(
    config: Dict[str, Any],
    previous: Optional[Dict[str, Any]] = None,
    verification: Optional[Dict[str, Any]] = None,
    diagnosis: Optional[Dict[str, Any]] = None,
    history: Optional[List[Dict[str, Any]]] = None,
) -> str:
    bounds = config["scenario"]
    compact_verification = (
        {
            key: verification[key]
            for key in _FEEDBACK_FIELDS
            if key in verification
        }
        if verification is not None
        else None
    )

    context = {
        "previous_scenario": previous,
        "safety_verification": compact_verification,
        "safety_diagnosis": diagnosis,
        "recent_history": _compact_history(history),
    }

    instructions = """
Generate exactly one candidate autonomous-driving vehicle cut-in scenario as strict JSON.

IMPORTANT RULES:

1. You generate SCENARIO PARAMETERS ONLY.
2. Never invent, predict, or provide CARLA simulation results.
3. Collision, TTC, minimum distance, lane deviation, and other safety measurements
   are determined only by CARLA after the scenario is executed.
4. The field "scenario_type" MUST be exactly "cut_in".
5. Respect every parameter bound.
6. Do not return explanations, markdown, comments, or extra text.
7. Return only one valid JSON object.
8. Do not copy the previous scenario unchanged.
9. Avoid scenarios that are overly similar to the recent history.
10. When safety verification and mutation guidance are provided, change the
    guided parameter in the stated direction and preserve unrelated parameters
    unless a small change is needed for validity or novelty.

CLOSED-LOOP SAFETY GUIDANCE:

The safety_verification contains measurements obtained from the previous CARLA run.

The safety_diagnosis contains a deterministic interpretation of those measurements.

If mutation guidance is present inside the safety diagnosis:

- Treat the measured CARLA result as authoritative.
- Use the numeric TTC, minimum distance, collision flag, closing speed, and
    estimated reaction distance in the diagnosis reasoning to understand the
    observed interaction; do not replace them with guessed measurements.
- Change the recommended mutation dimension in the recommended direction.
- A measured collision or low TTC is evidence to probe the measured failure
    boundary; use the stated direction rather than applying a generic safer or
    more dangerous adjustment.
- A small measured gap, high closing speed, or short estimated reaction
    distance should influence the candidate only through the provided diagnosis
    and mutation guidance.
- The suggested mutation step is guidance for the search, not a simulation result.
- Keep the resulting value within the specified bounds.
- Preserve the cut-in scenario structure.
- Make a meaningful change rather than returning the previous scenario.
- You may adjust the exact numerical value around the suggested direction when
  necessary to produce a valid and non-redundant scenario.
- Prefer changing the guided parameter while keeping unrelated parameters stable,
  unless a small additional change is needed to avoid redundancy or satisfy
  scenario validity.

For the first scenario, when no previous scenario or safety feedback exists,
generate a valid scenario anywhere within the allowed parameter space.

Required JSON keys:

scenario_id
scenario_type
ego_speed_kmh
npc_speed_kmh
initial_distance_m
ego_lane
npc_lane
cut_in_time_s
traffic_density
weather
simulation_duration_s

Parameter bounds and closed-loop context follow:

""" + json.dumps(
        {
            "parameter_space": bounds,
            "context": context,
        },
        indent=2,
    )

    return instructions