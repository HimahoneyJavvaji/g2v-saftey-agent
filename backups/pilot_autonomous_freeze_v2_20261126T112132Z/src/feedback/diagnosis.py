"""Deterministic diagnosis of measured safety outcomes."""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from typing import Any, Dict, Optional, Tuple

from src.verification.safety_verifier import SafetyResult, classify_risk


@dataclass(frozen=True)
class SafetyDiagnosis:
    safety_class: str
    primary_issue: str
    recommended_mutation_dimension: str
    mutation_direction: str
    reasoning: str
    collision_signal: bool = False
    ttc_signal: bool = False
    distance_signal: bool = False
    closing_speed_signal: bool = False
    contributing_parameters: Tuple[str, ...] = ()

    def as_dict(self) -> Dict[str, Any]:
        return asdict(self)

    def __getitem__(self, key: str) -> Any:
        return self.as_dict()[key]


def diagnose(
    result: SafetyResult,
    config: Dict[str, Any],
    duplicate: bool = False,
    scenario: Optional[Dict[str, Any]] = None,
) -> SafetyDiagnosis:
    """Classify measured data and select one bounded, metric-directed mutation."""
    thresholds = config["safety"]
    critical = float(thresholds["critical_ttc_threshold_s"])
    near_critical = float(thresholds["near_critical_ttc_threshold_s"])
    small_distance = float(thresholds["small_distance_threshold_m"])
    closing_limit = float(thresholds.get("high_closing_speed_threshold_mps", 5.0))
    available_ttc = []
    for metric, value in (
        ("projected_longitudinal", result.min_ttc_s),
        ("cut_in_rectangle_prediction", result.min_cut_in_ttc_s),
    ):
        try:
            numeric = float(value)
        except (OverflowError, TypeError, ValueError):
            continue
        if math.isfinite(numeric) and numeric >= 0.0:
            available_ttc.append((numeric, metric))
    diagnostic_ttc, diagnostic_ttc_metric = (
        min(available_ttc) if available_ttc else (None, "unavailable")
    )
    primary_ttc = result.min_ttc_s
    measurements = (
        f"CARLA measurements: collision={result.collision}; "
        f"minimum projected TTC={result.min_ttc_s if result.min_ttc_s is not None else 'unavailable'} s; "
        f"minimum cut-in rectangle TTC={result.min_cut_in_ttc_s if result.min_cut_in_ttc_s is not None else 'unavailable'} s; "
        f"diagnostic TTC={diagnostic_ttc if diagnostic_ttc is not None else 'unavailable'} s "
        f"({diagnostic_ttc_metric}); "
        f"minimum distance={result.min_distance_m if result.min_distance_m is not None else 'unavailable'} m; "
        f"maximum closing speed={result.max_closing_speed_mps if result.max_closing_speed_mps is not None else 'unavailable'} m/s; "
        f"estimated reaction distance={result.estimated_reaction_distance_m if result.estimated_reaction_distance_m is not None else 'unavailable'} m."
    )
    if not result.valid or not result.simulation_completed:
        return SafetyDiagnosis("INVALID", result.primary_issue or "invalid_execution", "simulation_duration_s", "increase", measurements + " This execution is not a safety outcome; increase the execution window for a valid measurement.", contributing_parameters=("simulation_duration_s",))
    if duplicate:
        safety_class = classify_risk(
            result.collision,
            result.min_ttc_s,
            result.valid,
            critical,
            near_critical,
            result.ttc_status,
        )
        return SafetyDiagnosis(
            safety_class, "redundant_scenario", "npc_speed_kmh", "increase",
            measurements + " The parameters repeat recent history; increase NPC speed to explore a distinct interaction while preserving the measured outcome as evidence.",
            collision_signal=result.collision,
            ttc_signal=diagnostic_ttc is not None,
            distance_signal=result.min_distance_m is not None,
            closing_speed_signal=result.max_closing_speed_mps is not None,
            contributing_parameters=("ego_speed_kmh", "npc_speed_kmh", "initial_distance_m", "cut_in_time_s"),
        )
    if result.collision:
        return SafetyDiagnosis("CRITICAL", "collision", "initial_distance_m", "increase", measurements + " CARLA recorded a collision. Increase initial distance to probe the collision boundary without discarding the observed failure.", collision_signal=True, ttc_signal=diagnostic_ttc is not None, distance_signal=result.min_distance_m is not None, closing_speed_signal=result.max_closing_speed_mps is not None, contributing_parameters=("initial_distance_m", "ego_speed_kmh", "npc_speed_kmh", "cut_in_time_s"))
    if primary_ttc is not None and primary_ttc < critical:
        if result.min_distance_m is not None and result.min_distance_m <= small_distance:
            dimension, direction = "initial_distance_m", "increase"
        elif result.max_closing_speed_mps is None:
            dimension, direction = "npc_speed_kmh", "increase"
        elif result.max_closing_speed_mps is not None and result.max_closing_speed_mps >= closing_limit:
            ego_speed = float((scenario or {}).get("ego_speed_kmh", 0.0))
            npc_speed = float((scenario or {}).get("npc_speed_kmh", 0.0))
            dimension = "npc_speed_kmh"
            direction = "decrease" if npc_speed >= ego_speed else "increase"
        else:
            dimension, direction = "cut_in_time_s", "increase"
        return SafetyDiagnosis("CRITICAL", "low_ttc", dimension, direction, measurements + f" TTC is below the critical threshold of {critical} s; change {dimension} {direction} to explore the critical boundary.", collision_signal=result.collision, ttc_signal=True, distance_signal=result.min_distance_m is not None, closing_speed_signal=result.max_closing_speed_mps is not None, contributing_parameters=(dimension, "ego_speed_kmh", "npc_speed_kmh"))
    if primary_ttc is not None and primary_ttc < near_critical:
        dimension = "initial_distance_m" if result.min_distance_m is not None and result.min_distance_m <= small_distance else "cut_in_time_s"
        return SafetyDiagnosis("NEAR_CRITICAL", "low_ttc", dimension, "decrease", measurements + f" TTC is between {critical} s and {near_critical} s; decrease {dimension} to probe greater interaction severity.", ttc_signal=True, distance_signal=result.min_distance_m is not None, closing_speed_signal=result.max_closing_speed_mps is not None, contributing_parameters=(dimension, "ego_speed_kmh", "npc_speed_kmh"))
    if result.min_distance_m is not None and result.min_distance_m <= small_distance:
        return SafetyDiagnosis("NEAR_CRITICAL", "small_distance", "initial_distance_m", "increase", measurements + f" Minimum distance is at or below the {small_distance} m proximity threshold; increase initial distance to probe its boundary.", distance_signal=True, ttc_signal=result.min_ttc_s is not None, contributing_parameters=("initial_distance_m", "ego_speed_kmh", "npc_speed_kmh"))
    if result.max_closing_speed_mps is not None and result.max_closing_speed_mps >= closing_limit:
        ego_speed = float((scenario or {}).get("ego_speed_kmh", 0.0))
        npc_speed = float((scenario or {}).get("npc_speed_kmh", 0.0))
        direction = "decrease" if npc_speed >= ego_speed else "increase"
        return SafetyDiagnosis("NON_CRITICAL", "high_closing_speed", "npc_speed_kmh", direction, measurements + f" Closing speed reached the {closing_limit} m/s high-speed threshold; move NPC speed toward ego speed to probe the interaction without treating it as a collision.", ttc_signal=result.min_ttc_s is not None, distance_signal=result.min_distance_m is not None, closing_speed_signal=True, contributing_parameters=("npc_speed_kmh", "ego_speed_kmh", "initial_distance_m"))
    if primary_ttc is None and result.ttc_status != "no_predicted_conflict":
        return SafetyDiagnosis(
            "UNKNOWN",
            "ttc_unavailable",
            "initial_distance_m",
            "decrease",
            measurements
            + " The primary projected TTC is unavailable and is not interpreted as safe; "
            + "the separate cut-in TTC remains supporting evidence only.",
            ttc_signal=diagnostic_ttc is not None,
            distance_signal=result.min_distance_m is not None,
            closing_speed_signal=result.max_closing_speed_mps is not None,
            contributing_parameters=(
                "initial_distance_m",
                "ego_speed_kmh",
                "npc_speed_kmh",
                "cut_in_time_s",
            ),
        )
    return SafetyDiagnosis("NON_CRITICAL", "high_ttc", "initial_distance_m", "decrease", measurements + " No critical TTC or collision was measured; decrease initial distance to search a more severe bounded interaction.", ttc_signal=diagnostic_ttc is not None, distance_signal=result.min_distance_m is not None, closing_speed_signal=result.max_closing_speed_mps is not None, contributing_parameters=("initial_distance_m", "ego_speed_kmh", "npc_speed_kmh", "cut_in_time_s"))
