"""Canonical parameter fingerprints and normalized scenario novelty."""
from __future__ import annotations

import hashlib
import json
import math
from typing import Any, Dict, Iterable, List, Sequence, Tuple


VARIABLE_FIELDS = (
    "ego_speed_kmh",
    "npc_speed_kmh",
    "initial_distance_m",
    "cut_in_time_s",
)


def _value(scenario: Any, field: str) -> float:
    value = scenario.get(field) if isinstance(scenario, dict) else getattr(scenario, field)
    number = float(value)
    if not math.isfinite(number):
        raise ValueError("{} must be finite".format(field))
    return number


def normalized_vector(scenario: Any, config: Dict[str, Any]) -> Tuple[float, ...]:
    bounds = config["scenario"]["bounds"]
    normalized = []
    for field in VARIABLE_FIELDS:
        low, high = (float(value) for value in bounds[field])
        if high <= low:
            raise ValueError("Invalid bounds for {}".format(field))
        value = _value(scenario, field)
        if value < low or value > high:
            raise ValueError("{} is outside configured bounds".format(field))
        normalized.append((value - low) / (high - low))
    return tuple(normalized)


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
    if distance_threshold < 0:
        raise ValueError("distance_threshold must be nonnegative")
    return any(
        normalized_l1(scenario, row.get("parameters", row), config)
        <= distance_threshold
        for row in history
    )


def underrepresented_region_score(
    scenario: Any,
    history: Sequence[Dict[str, Any]],
    config: Dict[str, Any],
    bins: int = 4,
) -> float:
    if bins < 1:
        raise ValueError("bins must be positive")
    vector = normalized_vector(scenario, config)

    def region(values: Iterable[float]) -> Tuple[int, ...]:
        return tuple(min(bins - 1, int(value * bins)) for value in values)

    target = region(vector)
    counts = {}
    for record in history:
        parameters = record.get("parameters", record)
        key = region(normalized_vector(parameters, config))
        counts[key] = counts.get(key, 0) + 1
    if not counts:
        return 1.0
    return 1.0 - float(counts.get(target, 0)) / float(max(counts.values()))
