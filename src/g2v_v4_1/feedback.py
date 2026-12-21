"""Non-imputing verifier feedback with separate maneuver and safety outcomes."""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from typing import Any, Dict, Optional

from .constants import (
    CRITICAL_TTC_THRESHOLD_S,
    MINIMUM_CENTER_DISTANCE_M,
    NEAR_CRITICAL_TTC_THRESHOLD_S,
)


def _finite(value: Any) -> Optional[float]:
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (OverflowError, TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _optional_bool(value: Any) -> Optional[bool]:
    if value is True or (isinstance(value, str) and value.strip().lower() in {"true", "1"}):
        return True
    if value is False or (isinstance(value, str) and value.strip().lower() in {"false", "0"}):
        return False
    return None


def _maneuver_status(verification: Dict[str, Any], simulation_completed: bool) -> str:
    if _optional_bool(verification.get("cut_in_completed")) is True:
        return "completed"
    raw_status = str(verification.get("maneuver_status") or "").strip().lower()
    if raw_status in {"completed", "reached_target", "success", "succeeded"}:
        return "completed"
    if raw_status == "failed" or verification.get("maneuver_failure_reason"):
        return "failed"
    if raw_status in {"incomplete", "in_progress", "not_started"}:
        return "incomplete" if simulation_completed else "unknown"
    completed_flag = _optional_bool(verification.get("cut_in_completed"))
    if completed_flag is False and simulation_completed:
        return "incomplete"
    return "unknown"


@dataclass(frozen=True)
class StructuredFeedback:
    maneuver_status: str
    maneuver_completed: Optional[bool]
    collision_detected: Optional[bool]
    critical_ttc_detected: Optional[bool]
    distance_violation_detected: Optional[bool]
    safety_verification_pass: Optional[bool]
    feedback_outcome: str
    simulation_completed: bool
    verification_valid: Optional[bool]
    min_ttc_s: Optional[float]
    min_ttc_timestamp_s: Optional[float]
    min_cut_in_ttc_s: Optional[float]
    min_cut_in_ttc_timestamp_s: Optional[float]
    ttc_status: str
    ttc_reason: str
    min_distance_m: Optional[float]
    closing_speed_mps: Optional[float]
    max_closing_speed_mps: Optional[float]
    collision_timestamp_s: Optional[float]
    collision_events: Optional[list]
    collision_callback_count: Optional[int]
    failure_reason: Optional[str]
    scenario_parameters: Dict[str, Any]
    adaptation_intent: str
    recommended_dimension: Optional[str]
    recommended_direction: Optional[str]
    rationale: str

    def as_dict(self) -> Dict[str, Any]:
        return asdict(self)


def build_feedback(
    verification: Dict[str, Any],
    scenario: Dict[str, Any],
    safety_config: Optional[Dict[str, Any]] = None,
    failure_reason: Optional[str] = None,
) -> StructuredFeedback:
    safety = safety_config or {}
    critical_threshold = float(
        safety.get("critical_ttc_threshold_s", CRITICAL_TTC_THRESHOLD_S)
    )
    near_threshold = float(
        safety.get("near_critical_ttc_threshold_s", NEAR_CRITICAL_TTC_THRESHOLD_S)
    )
    distance_threshold = float(
        safety.get("small_distance_threshold_m", MINIMUM_CENTER_DISTANCE_M)
    )
    if (
        critical_threshold != CRITICAL_TTC_THRESHOLD_S
        or near_threshold != NEAR_CRITICAL_TTC_THRESHOLD_S
        or distance_threshold != MINIMUM_CENTER_DISTANCE_M
    ):
        raise ValueError("V4.1 safety thresholds are frozen")

    simulation_completed = _optional_bool(
        verification.get("simulation_completed")
    ) is True
    verification_valid = _optional_bool(verification.get("valid"))
    collision = _optional_bool(
        verification.get("collision", verification.get("collision_detected"))
    )
    ttc = _finite(verification.get("min_ttc_s"))
    distance = _finite(verification.get("min_distance_m"))
    closing = _finite(
        verification.get(
            "max_closing_speed_mps",
            verification.get("closing_speed_mps"),
        )
    )
    ttc_status = str(verification.get("ttc_status") or "insufficient_evidence")
    ttc_reason = str(verification.get("ttc_reason") or "no_ttc_status_recorded")

    if ttc is not None and ttc < 0.0:
        ttc_status = "invalid_measurement"
        ttc_reason = "negative_min_ttc_s"
        critical_ttc = None
    elif ttc is None:
        critical_ttc = None
    else:
        critical_ttc = ttc < critical_threshold

    if distance is None or distance < 0.0:
        distance_violation = None
    else:
        distance_violation = distance < distance_threshold

    criteria = (collision, critical_ttc, distance_violation)
    if any(value is True for value in criteria):
        safety_pass = False
    elif (
        all(value is False for value in criteria)
        and simulation_completed
        and verification_valid is True
    ):
        safety_pass = True
    else:
        safety_pass = None

    maneuver_status = _maneuver_status(verification, simulation_completed)
    maneuver_completed = (
        True if maneuver_status == "completed"
        else False if maneuver_status in {"incomplete", "failed"}
        else None
    )
    resolved_failure = (
        failure_reason
        or verification.get("failure_reason")
        or verification.get("maneuver_failure_reason")
    )
    min_ttc_timestamp = _finite(verification.get("min_ttc_timestamp_s"))
    cut_in_ttc = _finite(verification.get("min_cut_in_ttc_s"))
    cut_in_ttc_timestamp = _finite(
        verification.get("min_cut_in_ttc_timestamp_s")
    )
    collision_timestamp = _finite(verification.get("collision_timestamp_s"))
    collision_events = verification.get("collision_events")
    if isinstance(collision_events, list):
        collision_events = [dict(event) if isinstance(event, dict) else event for event in collision_events]
    else:
        collision_events = None
    parameters = {
        key: scenario.get(key)
        for key in (
            "ego_speed_kmh",
            "npc_speed_kmh",
            "initial_distance_m",
            "cut_in_time_s",
            "simulation_duration_s",
        )
    }

    if collision is True:
        outcome = "collision"
        intent = "deescalate_after_collision"
        dimension = "initial_distance_m"
        direction = "increase"
        rationale = "A collision was measured; preserve it as critical regardless of maneuver completion."
    elif critical_ttc is True:
        outcome = "critical_ttc"
        intent = "explore_critical_boundary"
        dimension = "initial_distance_m"
        direction = "increase"
        rationale = "Measured finite TTC is below the frozen 1.0 s threshold."
    elif maneuver_status in {"incomplete", "failed"}:
        outcome = "maneuver_incomplete"
        intent = "novelty_only"
        dimension = None
        direction = None
        rationale = (
            "The target maneuver did not complete; retain independent measurements "
            "but do not label this run safe or a negative target-maneuver example."
        )
    elif (
        distance_violation is True
        or (ttc is not None and ttc >= 0.0 and ttc < near_threshold)
    ):
        outcome = "near_critical"
        intent = "refine_near_boundary"
        dimension = "cut_in_time_s"
        direction = "increase"
        rationale = "A measured TTC or center-distance value is inside a frozen near-boundary threshold."
    elif (
        simulation_completed
        and verification_valid is True
        and maneuver_status == "completed"
        and collision is False
        and critical_ttc is False
        and distance_violation is False
        and ttc is not None
        and ttc >= near_threshold
    ):
        outcome = "too_safe"
        intent = "increase_interaction_bounded"
        dimension = "initial_distance_m"
        direction = "decrease"
        rationale = (
            "A completed target maneuver has finite TTC outside the frozen near-critical "
            "range and center distance at least 8.0 m."
        )
    else:
        outcome = "unknown"
        intent = "novelty_only"
        dimension = None
        direction = None
        rationale = "Required measurements or execution evidence are unavailable; no safety value was imputed."

    if resolved_failure is None and maneuver_status == "failed":
        resolved_failure = "maneuver_failed"
    elif resolved_failure is None and maneuver_status == "incomplete":
        resolved_failure = "maneuver_incomplete"

    return StructuredFeedback(
        maneuver_status=maneuver_status,
        maneuver_completed=maneuver_completed,
        collision_detected=collision,
        critical_ttc_detected=critical_ttc,
        distance_violation_detected=distance_violation,
        safety_verification_pass=safety_pass,
        feedback_outcome=outcome,
        simulation_completed=simulation_completed,
        verification_valid=verification_valid,
        min_ttc_s=ttc,
        min_ttc_timestamp_s=min_ttc_timestamp,
        min_cut_in_ttc_s=cut_in_ttc,
        min_cut_in_ttc_timestamp_s=cut_in_ttc_timestamp,
        ttc_status=ttc_status,
        ttc_reason=ttc_reason,
        min_distance_m=distance,
        closing_speed_mps=closing,
        max_closing_speed_mps=closing,
        collision_timestamp_s=collision_timestamp,
        collision_events=collision_events,
        collision_callback_count=verification.get("collision_callback_count"),
        failure_reason=str(resolved_failure) if resolved_failure is not None else None,
        scenario_parameters=parameters,
        adaptation_intent=intent,
        recommended_dimension=dimension,
        recommended_direction=direction,
        rationale=rationale,
    )
