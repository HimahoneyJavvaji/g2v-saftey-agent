"""Loading and invariants for the isolated V4.1 configuration."""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Union

import yaml

from .constants import (
    CRITICAL_TTC_THRESHOLD_S,
    MINIMUM_CENTER_DISTANCE_M,
    MINIMUM_CUT_IN_GAP_M,
    NEAR_CRITICAL_TTC_THRESHOLD_S,
    NEUTRAL_COMPONENT_SCORE,
    REGION_COVERAGE_VERSION,
    SELECTION_WEIGHTS,
)


def validate_config(config: Dict[str, Any]) -> Dict[str, Any]:
    if not isinstance(config, dict):
        raise ValueError("V4.1 configuration must be a mapping")
    if config.get("version") != "g2v-v4.1":
        raise ValueError("V4.1 configuration version must be 'g2v-v4.1'")

    safety = config.get("safety", {})
    frozen_safety = {
        "critical_ttc_threshold_s": CRITICAL_TTC_THRESHOLD_S,
        "near_critical_ttc_threshold_s": NEAR_CRITICAL_TTC_THRESHOLD_S,
        "small_distance_threshold_m": MINIMUM_CENTER_DISTANCE_M,
    }
    for key, expected in frozen_safety.items():
        if float(safety.get(key, float("nan"))) != expected:
            raise ValueError("{} is frozen at {}".format(key, expected))

    feasibility = config.get("feasibility", {})
    if float(feasibility.get("minimum_gap_m", float("nan"))) != MINIMUM_CUT_IN_GAP_M:
        raise ValueError(
            "The strict feasibility minimum gap is frozen at {} m".format(
                MINIMUM_CUT_IN_GAP_M
            )
        )
    if feasibility.get("comparison") != "strictly_greater_than":
        raise ValueError("Cut-in feasibility must remain a strict greater-than gate")

    settings = config.get("g2v_v4_1")
    if not isinstance(settings, dict):
        raise ValueError("V4.1 settings are missing")
    if settings.get("region_coverage_version") != REGION_COVERAGE_VERSION:
        raise ValueError("Unvalidated region coverage implementation requested")
    if float(settings.get("neutral_region_score", float("nan"))) != NEUTRAL_COMPONENT_SCORE:
        raise ValueError("The V4.1 region score must remain neutral at 0.5")
    if settings.get("selection_weights") != SELECTION_WEIGHTS:
        raise ValueError("V4.1 selection weights must remain frozen at the V4 values")
    if int(settings.get("retries_per_candidate", -1)) != 1:
        raise ValueError("The initial V4.1 retry budget is frozen at one retry")
    if int(settings.get("candidate_limit", 0)) != 3:
        raise ValueError("The initial V4.1 candidate budget is frozen at three")
    if float(settings.get("generation_deadline_seconds", 0.0)) <= 0.0:
        raise ValueError("generation_deadline_seconds must be positive")
    if "bounds" not in config.get("scenario", {}):
        raise ValueError("Scenario parameter bounds are required")
    return config


def load_config(path: Union[str, Path]) -> Dict[str, Any]:
    with Path(path).open("r", encoding="utf-8") as handle:
        config = yaml.safe_load(handle)
    return validate_config(config)
