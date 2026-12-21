"""Deterministic numeric-search baseline without semantic diagnosis feedback."""
from __future__ import annotations

import math
from typing import Any, Dict, Optional, Tuple

from .random_generator import RandomGenerator
from .schema import CutInScenario


SEARCH_FIELDS = (
    "ego_speed_kmh",
    "npc_speed_kmh",
    "initial_distance_m",
    "cut_in_time_s",
)


def _severity(value: Any, threshold: float, lower_is_riskier: bool) -> float:
    try:
        numeric = float(value)
    except (OverflowError, TypeError, ValueError):
        return 0.0
    if not math.isfinite(numeric) or numeric < 0.0 or threshold <= 0.0:
        return 0.0
    if lower_is_riskier:
        return max(0.0, min(1.0, (threshold - numeric) / threshold))
    return max(0.0, min(1.0, numeric / threshold))


def numeric_safety_objective(
    verification: Optional[Dict[str, Any]],
    config: Dict[str, Any],
) -> float:
    """Reduce measured safety outcomes to a bounded numeric search objective."""
    if not isinstance(verification, dict):
        return 0.0
    if not (
        str(verification.get("simulation_completed", False)).lower()
        in {"true", "1"}
        and str(verification.get("valid", False)).lower() in {"true", "1"}
    ):
        return 0.0
    safety = config["safety"]
    collision = (
        verification.get("collision") is True
        or str(verification.get("collision", "")).lower() in {"true", "1"}
    )
    ttc_severity = max(
        _severity(
            verification.get("min_ttc_s"),
            float(safety["near_critical_ttc_threshold_s"]),
            True,
        ),
        _severity(
            verification.get("min_cut_in_ttc_s"),
            float(safety["near_critical_ttc_threshold_s"]),
            True,
        ),
    )
    distance_severity = _severity(
        verification.get("min_distance_m"),
        float(safety["small_distance_threshold_m"]),
        True,
    )
    closing_severity = _severity(
        verification.get("max_closing_speed_mps"),
        float(safety.get("high_closing_speed_threshold_mps", 5.0)),
        False,
    )
    return max(
        1.0 if collision else 0.0,
        ttc_severity,
        distance_severity,
        closing_severity,
    )


class NumericSearchGenerator:
    """Cycle bounded numeric coordinates and refine steps by measured objective."""

    def __init__(self, config: Dict[str, Any], seed: int) -> None:
        self.config = config
        self.initial_generator = RandomGenerator(config, seed)
        settings = config.get("search_only", {})
        self.base_step_fraction = float(
            settings.get("step_fraction", 0.10)
        )

    def generate(
        self,
        previous: Optional[CutInScenario],
        verification: Optional[Dict[str, Any]],
        iteration: int,
    ) -> Tuple[CutInScenario, Dict[str, Any]]:
        if previous is None:
            return self.initial_generator.generate(), {
                "strategy": "seeded_random_initialization",
                "numeric_objective": None,
            }

        objective = numeric_safety_objective(verification, self.config)
        coordinate_step = max(0, int(iteration) - 1)
        field_name = SEARCH_FIELDS[(coordinate_step // 2) % len(SEARCH_FIELDS)]
        direction = "increase" if coordinate_step % 2 == 0 else "decrease"
        low, high = (
            float(value)
            for value in self.config["scenario"]["bounds"][field_name]
        )
        current = float(getattr(previous, field_name))
        adaptive_fraction = self.base_step_fraction * (1.0 - 0.5 * objective)
        delta = (high - low) * adaptive_fraction
        sign = 1.0 if direction == "increase" else -1.0
        proposed = max(low, min(high, current + sign * delta))

        if proposed == current:
            direction = "decrease" if direction == "increase" else "increase"
            sign *= -1.0
            proposed = max(low, min(high, current + sign * delta))
        if proposed == current:
            for field_name in SEARCH_FIELDS:
                field_low, field_high = (
                    float(value)
                    for value in self.config["scenario"]["bounds"][field_name]
                )
                field_current = float(getattr(previous, field_name))
                if field_high <= field_low:
                    continue
                field_direction = (
                    "decrease" if field_current >= field_high else "increase"
                )
                field_sign = -1.0 if field_direction == "decrease" else 1.0
                replacement = max(
                    field_low,
                    min(
                        field_high,
                        field_current
                        + field_sign
                        * (field_high - field_low)
                        * adaptive_fraction,
                    ),
                )
                if replacement != field_current:
                    current = field_current
                    proposed = replacement
                    direction = field_direction
                    break
        if proposed == current:
            raise ValueError("Numeric search reached all configured parameter bounds")

        data = previous.model_dump()
        data.pop("scenario_id", None)
        data[field_name] = proposed
        scenario = CutInScenario(**data)
        return scenario, {
            "strategy": "bounded_coordinate_search",
            "numeric_objective": objective,
            "coordinate": field_name,
            "direction": direction,
            "step_fraction": adaptive_fraction,
        }
