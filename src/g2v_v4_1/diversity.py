"""Canonical parameter fingerprints, novelty, and neutral region scoring."""
from __future__ import annotations

import hashlib
import json
import math
from typing import Any, Dict, Sequence, Tuple

from .constants import NEUTRAL_COMPONENT_SCORE, REGION_COVERAGE_VERSION


VARIABLE_FIELDS = (
    "ego_speed_kmh",
    "npc_speed_kmh",
    "initial_distance_m",
    "cut_in_time_s",
)


def _value(scenario: Any, field: str) -> float:
    value = scenario.get(field) if isinstance(scenario, dict) else getattr(scenario, field)
    if isinstance(value, bool):
        raise ValueError("{} must be numeric".format(field))
    number = float(value)
    if not math.isfinite(number):
        raise ValueError("{} must be finite".format(field))
    return number


def normalized_vector(scenario: Any, config: Dict[str, Any]) -> Tuple[float, ...]:
    bounds = config["scenario"]["bounds"]
    vector = []
    for field in VARIABLE_FIELDS:
        low, high = (float(value) for value in bounds[field])
        if high <= low:
            raise ValueError("Invalid bounds for {}".format(field))
        value = _value(scenario, field)
        if value < low or value > high:
            raise ValueError("{} is outside configured bounds".format(field))
        vector.append((value - low) / (high - low))
    return tuple(vector)


def canonical_fingerprint(scenario: Any, config: Dict[str, Any]) -> str:
    payload = {
        field: round(value, 9)
        for field, value in zip(VARIABLE_FIELDS, normalized_vector(scenario, config))
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def normalized_l1(first: Any, second: Any, config: Dict[str, Any]) -> float:
    left = normalized_vector(first, config)
    right = normalized_vector(second, config)
    return sum(abs(a - b) for a, b in zip(left, right)) / float(len(left))


def novelty_score(
    scenario: Any,
    history: Sequence[Dict[str, Any]],
    config: Dict[str, Any],
) -> float:
    parameters = [row.get("parameters", row) for row in history]
    if not parameters:
        return 1.0
    nearest = min(normalized_l1(scenario, item, config) for item in parameters)
    return max(0.0, min(1.0, nearest))


def is_near_duplicate(
    scenario: Any,
    history: Sequence[Dict[str, Any]],
    config: Dict[str, Any],
    distance_threshold: float,
) -> bool:
    if distance_threshold < 0.0:
        raise ValueError("distance_threshold must be nonnegative")
    return any(
        normalized_l1(scenario, row.get("parameters", row), config) <= distance_threshold
        for row in history
    )


def region_coverage_score(
    scenario: Any,
    history: Sequence[Dict[str, Any]],
    config: Dict[str, Any],
) -> Dict[str, Any]:
    if REGION_COVERAGE_VERSION != "neutral_v1":
        raise ValueError("Unsupported region coverage version")
    normalized_vector(scenario, config)
    for row in history:
        normalized_vector(row.get("parameters", row), config)
    return {
        "score": NEUTRAL_COMPONENT_SCORE,
        "version": REGION_COVERAGE_VERSION,
        "discriminative": False,
        "reason": "region coverage remains neutral pending independent evaluation",
    }
