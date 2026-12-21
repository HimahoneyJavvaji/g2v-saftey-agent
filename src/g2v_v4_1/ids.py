"""Stable internal scenario identifiers for V4.1."""
from __future__ import annotations

import hashlib
import json
import math
from typing import Any, Dict


PARAMETER_FIELDS = (
    "ego_speed_kmh",
    "npc_speed_kmh",
    "initial_distance_m",
    "cut_in_time_s",
)


def parameter_vector(scenario: Any) -> Dict[str, float]:
    result = {}
    for field in PARAMETER_FIELDS:
        value = scenario.get(field) if isinstance(scenario, dict) else getattr(scenario, field, None)
        if isinstance(value, bool):
            raise ValueError("{} must be numeric".format(field))
        try:
            number = float(value)
        except (TypeError, ValueError, OverflowError):
            raise ValueError("{} must be numeric".format(field))
        if not math.isfinite(number):
            raise ValueError("{} must be finite".format(field))
        result[field] = number
    return result


def deterministic_scenario_id(
    master_seed: int,
    candidate_index: int,
    retry_index: int,
    scenario: Any,
) -> str:
    payload = {
        "master_seed": int(master_seed),
        "candidate_index": int(candidate_index),
        "retry_index": int(retry_index),
        "parameters": parameter_vector(scenario),
    }
    encoded = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")
    return "g2v4-1-{}".format(hashlib.sha256(encoded).hexdigest())
