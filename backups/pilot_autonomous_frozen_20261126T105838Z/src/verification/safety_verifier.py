"""Deterministic verification and classification of measured CARLA data."""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Optional


@dataclass(frozen=True)
class SafetyResult:
    valid: bool
    simulation_completed: bool
    collision: bool
    min_ttc_s: Optional[float]
    min_distance_m: Optional[float]
    max_lane_deviation_m: Optional[float]
    collision_timestamp_s: Optional[float]
    min_ttc_timestamp_s: Optional[float]
    risk_level: str
    primary_issue: str
    max_closing_speed_mps: Optional[float] = None
    estimated_reaction_distance_m: Optional[float] = None
    ttc_status: str = "insufficient_evidence"
    ttc_reason: str = "no_ttc_status_recorded"
    min_bounding_box_clearance_m: Optional[float] = None
    bounding_box_clearance_status: str = "insufficient_evidence"
    cut_in_completed: bool = False
    lane_transition_status: str = "not_started"
    lane_transition_start_s: Optional[float] = None
    lane_transition_reached_s: Optional[float] = None
    target_npc_lane_id: Optional[int] = None
    mean_absolute_ego_speed_error_kmh: Optional[float] = None
    mean_absolute_npc_speed_error_kmh: Optional[float] = None
    collision_timestamp_raw_s: Optional[float] = None
    simulation_start_timestamp_s: Optional[float] = None
    collision_events: Optional[List[Dict[str, Any]]] = None
    collision_callback_count: Optional[int] = None
    min_ttc_metric: Optional[str] = None
    min_cut_in_ttc_s: Optional[float] = None
    min_cut_in_ttc_timestamp_s: Optional[float] = None
    cut_in_ttc_status: str = "insufficient_evidence"
    cut_in_ttc_reason: str = "no_cut_in_ttc_status_recorded"
    bounding_box_overlap_observed: Optional[bool] = None
    predicted_future_overlap_observed: Optional[bool] = None
    predicted_overlap_at_t0_observed: Optional[bool] = None
    maneuver_status: str = "not_started"
    maneuver_start_s: Optional[float] = None
    maneuver_failure_reason: Optional[str] = None

    def as_dict(self) -> Dict[str, Any]:
        return self.__dict__.copy()


def classify_risk(
    collision: bool,
    min_ttc_s: Optional[float],
    valid: bool,
    critical: float,
    near: float,
    ttc_status: str = "insufficient_evidence",
) -> str:
    if not valid:
        return "INVALID"
    if collision or (min_ttc_s is not None and min_ttc_s < critical):
        return "CRITICAL"
    if min_ttc_s is not None and min_ttc_s < near:
        return "NEAR_CRITICAL"
    if ttc_status == "finite" and min_ttc_s is not None:
        return "NON_CRITICAL"
    if ttc_status == "no_predicted_conflict":
        return "NON_CRITICAL"
    if ttc_status in {"insufficient_evidence", "invalid_measurement"}:
        return "UNKNOWN"
    if min_ttc_s is None:
        return "UNKNOWN"
    return "NON_CRITICAL"


def _finite_nonnegative_rows(
    rows: List[Dict[str, Any]],
    field: str,
) -> List[Dict[str, Any]]:
    selected = []
    for row in rows:
        value = row.get(field)
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            continue
        try:
            numeric_value = float(value)
        except (OverflowError, TypeError, ValueError):
            continue
        if math.isfinite(numeric_value) and numeric_value >= 0.0:
            selected.append(row)
    return selected


def _finite_number(value: Any) -> Optional[float]:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    try:
        numeric = float(value)
    except (OverflowError, TypeError, ValueError):
        return None
    return numeric if math.isfinite(numeric) else None


def _finite_sample_values(
    rows: List[Dict[str, Any]],
    field: str,
    nonnegative: bool = False,
) -> List[float]:
    values = []
    for row in rows:
        numeric = _finite_number(row.get(field))
        if numeric is None or (nonnegative and numeric < 0.0):
            continue
        values.append(numeric)
    return values


def _first_collision_timestamp(
    collision_timestamp_s: Optional[float],
    collision_events: Optional[List[Dict[str, Any]]],
) -> Optional[float]:
    candidates = []
    value = _finite_number(collision_timestamp_s)
    if value is not None and value >= 0.0:
        candidates.append(value)
    if isinstance(collision_events, list):
        for event in collision_events:
            if not isinstance(event, dict):
                continue
            value = _finite_number(event.get("timestamp_run_relative_s"))
            if value is not None and value >= 0.0:
                candidates.append(value)
    return min(candidates) if candidates else None


def verify_samples(
    samples: Iterable[Dict[str, float]],
    collision: bool,
    completed: bool,
    thresholds: Dict[str, float],
    valid: bool = True,
    collision_timestamp_s: Optional[float] = None,
    collision_timestamp_raw_s: Optional[float] = None,
    simulation_start_timestamp_s: Optional[float] = None,
    collision_events: Optional[List[Dict[str, Any]]] = None,
) -> SafetyResult:
    rows = list(samples)
    if collision:
        collision_timestamp_s = _first_collision_timestamp(
            collision_timestamp_s,
            collision_events,
        )
    collision_callback_count = (
        len(collision_events) if isinstance(collision_events, list) else None
    )
    if not rows or not completed:
        return SafetyResult(
            False,
            completed,
            collision,
            None,
            None,
            None,
            collision_timestamp_s,
            None,
            "INVALID",
            "missing_simulation_data",
            collision_timestamp_raw_s=collision_timestamp_raw_s,
            simulation_start_timestamp_s=simulation_start_timestamp_s,
            collision_events=collision_events,
            collision_callback_count=collision_callback_count,
        )
    if collision:
        measurement_rows = [
            row
            for row in rows
            if collision_timestamp_s is not None
            and _finite_number(row.get("timestamp_s")) is not None
            and _finite_number(row.get("timestamp_s")) < collision_timestamp_s
        ]
    else:
        measurement_rows = rows

    finite_ttc_rows = _finite_nonnegative_rows(measurement_rows, "ttc_s")
    finite_cut_in_ttc_rows = _finite_nonnegative_rows(
        measurement_rows,
        "cut_in_ttc_s",
    )
    min_ttc_row = (
        min(finite_ttc_rows, key=lambda row: float(row["ttc_s"]))
        if finite_ttc_rows else None
    )
    min_ttc = float(min_ttc_row["ttc_s"]) if min_ttc_row is not None else None
    min_cut_in_ttc_row = (
        min(
            finite_cut_in_ttc_rows,
            key=lambda row: float(row["cut_in_ttc_s"]),
        )
        if finite_cut_in_ttc_rows else None
    )
    min_cut_in_ttc = (
        float(min_cut_in_ttc_row["cut_in_ttc_s"])
        if min_cut_in_ttc_row is not None
        else None
    )
    distance_values = _finite_sample_values(
        measurement_rows,
        "distance_m",
        nonnegative=True,
    )
    min_distance = min(distance_values) if distance_values else None
    deviation_values = _finite_sample_values(
        measurement_rows,
        "lane_deviation_m",
        nonnegative=True,
    )
    max_deviation = max(deviation_values) if deviation_values else None
    closing_speed_values = _finite_sample_values(
        measurement_rows,
        "closing_speed_mps",
    )
    max_closing_speed = (
        max(closing_speed_values) if closing_speed_values else None
    )
    ego_speed_at_min_ttc = min_ttc_row.get("ego_speed_kmh_actual") if min_ttc_row is not None else None
    estimated_reaction_distance = (
        float(ego_speed_at_min_ttc) / 3.6 * float(min_ttc)
        if min_ttc is not None and ego_speed_at_min_ttc is not None
        else None
    )
    statuses = [str(row.get("ttc_status", "")) for row in measurement_rows]
    if finite_ttc_rows:
        ttc_status = "finite"
        ttc_reason = next(
            (
                row.get("ttc_reason")
                for row in finite_ttc_rows
                if row.get("ttc_reason")
            ),
            "finite_projected_longitudinal_ttc",
        )
    elif "non_closing" in statuses:
        ttc_status = "non_closing"
        ttc_reason = next(
            (
                row.get("ttc_reason")
                for row in measurement_rows
                if row.get("ttc_status") == "non_closing"
            ),
            "longitudinal_closing_speed_not_above_threshold",
        )
    elif "outside_lateral_corridor" in statuses:
        ttc_status = "outside_lateral_corridor"
        ttc_reason = next(
            (
                row.get("ttc_reason")
                for row in measurement_rows
                if row.get("ttc_status") == "outside_lateral_corridor"
            ),
            "center_lateral_gap_exceeds_configured_corridor",
        )
    elif "no_predicted_conflict" in statuses:
        ttc_status = "no_predicted_conflict"
        ttc_reason = next(
            (
                row.get("ttc_reason")
                for row in measurement_rows
                if row.get("ttc_status") == "no_predicted_conflict"
            ),
            "no_vehicle_conflict_predicted",
        )
    elif "invalid_measurement" in statuses:
        ttc_status = "invalid_measurement"
        ttc_reason = next(
            (
                row.get("ttc_reason")
                for row in measurement_rows
                if row.get("ttc_status") == "invalid_measurement"
            ),
            "invalid_ttc_measurement",
        )
    elif "insufficient_evidence" in statuses:
        ttc_status = "insufficient_evidence"
        ttc_reason = next(
            (
                row.get("ttc_reason")
                for row in measurement_rows
                if row.get("ttc_status") == "insufficient_evidence"
            ),
            "insufficient_ttc_evidence",
        )
    else:
        ttc_status = "insufficient_evidence"
        ttc_reason = "projected_ttc_missing_without_status"
    if collision and not measurement_rows:
        ttc_status = "insufficient_evidence"
        ttc_reason = "no_pre_collision_samples_or_collision_timestamp"

    cut_in_ttc_statuses = [
        str(row.get("cut_in_ttc_status", row.get("ttc_status", "")))
        for row in measurement_rows
    ]
    cut_in_ttc_reasons = [
        str(row.get("cut_in_ttc_reason", row.get("ttc_reason", "")))
        for row in measurement_rows
    ]
    if finite_cut_in_ttc_rows:
        cut_in_ttc_status = "finite"
        cut_in_ttc_reason = next(
            (
                row.get("cut_in_ttc_reason", row.get("ttc_reason"))
                for row in finite_cut_in_ttc_rows
                if row.get(
                    "cut_in_ttc_reason",
                    row.get("ttc_reason"),
                )
            ),
            "constant_velocity_oriented_vehicle_overlap",
        )
    elif "no_predicted_conflict" in cut_in_ttc_statuses:
        cut_in_ttc_status = "no_predicted_conflict"
        cut_in_ttc_reason = next(
            (
                reason
                for row, reason in zip(measurement_rows, cut_in_ttc_reasons)
                if row.get("cut_in_ttc_status", row.get("ttc_status"))
                == "no_predicted_conflict"
            ),
            "no_vehicle_rectangle_overlap_predicted",
        )
    elif "invalid_measurement" in cut_in_ttc_statuses:
        cut_in_ttc_status = "invalid_measurement"
        cut_in_ttc_reason = next(
            (
                reason
                for row, reason in zip(measurement_rows, cut_in_ttc_reasons)
                if row.get("cut_in_ttc_status", row.get("ttc_status"))
                == "invalid_measurement"
            ),
            "invalid_ttc_measurement",
        )
    else:
        cut_in_ttc_status = "insufficient_evidence"
        cut_in_ttc_reason = next(
            (
                reason
                for row, reason in zip(measurement_rows, cut_in_ttc_reasons)
                if row.get("cut_in_ttc_status", row.get("ttc_status"))
                == "insufficient_evidence"
            ),
            "insufficient_ttc_evidence",
        )

    clearance_values = []
    for row in measurement_rows:
        value = row.get("bounding_box_clearance_m")
        if isinstance(value, (int, float)) and math.isfinite(float(value)):
            clearance_values.append(float(value))
    min_clearance = min(clearance_values) if clearance_values else None
    clearance_status = (
        "measured" if clearance_values
        else "insufficient_evidence"
    )

    if any("npc_cut_in_completed" in row for row in rows):
        completed_transitions = [
            row for row in rows if row.get("npc_cut_in_completed") is True
        ]
    else:
        completed_transitions = [
            row for row in rows
            if row.get("npc_lane_transition_status") == "reached_target"
        ]
    cut_in_completed = bool(completed_transitions)
    lane_transition_status = (
        "reached_target" if completed_transitions
        else "failed" if any(row.get("npc_maneuver_status") == "failed" for row in rows)
        else "in_progress" if any(row.get("npc_lane_transition_status") == "in_progress" for row in rows)
        else "not_started" if any(row.get("npc_lane_transition_status") == "not_started" for row in rows)
        else "incomplete"
    )
    lane_transition_start_rows = [row for row in rows if row.get("npc_lane_transition_start_s") is not None]
    lane_transition_reached_rows = completed_transitions
    lane_transition_start_s = lane_transition_start_rows[0].get("npc_lane_transition_start_s") if lane_transition_start_rows else None
    lane_transition_reached_s = lane_transition_reached_rows[0].get("timestamp_s") if lane_transition_reached_rows else None
    target_npc_lane_id = next((row.get("npc_target_lane_id") for row in rows if row.get("npc_target_lane_id") is not None), None)
    if any("npc_maneuver_status" in row for row in rows):
        maneuver_status = next(
            (
                row["npc_maneuver_status"]
                for row in reversed(rows)
                if row.get("npc_maneuver_status")
            ),
            "not_started",
        )
    elif cut_in_completed:
        maneuver_status = "completed"
    elif any(row.get("npc_lane_transition_status") == "in_progress" for row in rows):
        maneuver_status = "in_progress"
    else:
        maneuver_status = "not_started"
    maneuver_failure_reason = next(
        (
            row.get("npc_maneuver_failure_reason")
            for row in reversed(rows)
            if row.get("npc_maneuver_failure_reason")
        ),
        None,
    )
    maneuver_start_s = next(
        (
            row.get("npc_maneuver_start_s")
            for row in rows
            if row.get("npc_maneuver_start_s") is not None
        ),
        None,
    )
    overlap_values = [
        row["bounding_box_overlap"]
        for row in measurement_rows
        if isinstance(row.get("bounding_box_overlap"), bool)
    ]
    predicted_overlap_values = [
        row["predicted_future_overlap"]
        for row in measurement_rows
        if isinstance(row.get("predicted_future_overlap"), bool)
    ]
    predicted_overlap_at_t0_values = [
        row["predicted_overlap_at_t0"]
        for row in measurement_rows
        if isinstance(row.get("predicted_overlap_at_t0"), bool)
    ]
    current_overlap_values = [
        row.get(
            "current_bounding_box_overlap",
            row.get("bounding_box_overlap"),
        )
        for row in measurement_rows
        if isinstance(
            row.get(
                "current_bounding_box_overlap",
                row.get("bounding_box_overlap"),
            ),
            bool,
        )
    ]

    ego_target_errors = [
        abs(float(row["ego_speed_target_kmh"]) - float(row["ego_speed_kmh_actual"]))
        for row in rows
        if row.get("ego_speed_target_kmh") is not None and row.get("ego_speed_kmh_actual") is not None
    ]
    npc_target_errors = [
        abs(float(row["npc_speed_target_kmh"]) - float(row["npc_speed_kmh_actual"]))
        for row in rows
        if row.get("npc_speed_target_kmh") is not None and row.get("npc_speed_kmh_actual") is not None
    ]
    mean_ego_error = sum(ego_target_errors) / len(ego_target_errors) if ego_target_errors else None
    mean_npc_error = sum(npc_target_errors) / len(npc_target_errors) if npc_target_errors else None

    risk = classify_risk(
        collision,
        min_ttc,
        valid,
        thresholds["critical_ttc_threshold_s"],
        thresholds["near_critical_ttc_threshold_s"],
        ttc_status,
    )
    issue = (
        "collision"
        if collision
        else "low_ttc"
        if min_ttc is not None
        and min_ttc < thresholds["near_critical_ttc_threshold_s"]
        else "none"
    )
    return SafetyResult(
        valid=valid,
        simulation_completed=completed,
        collision=collision,
        min_ttc_s=min_ttc,
        min_distance_m=min_distance,
        max_lane_deviation_m=max_deviation,
        collision_timestamp_s=collision_timestamp_s,
        min_ttc_timestamp_s=(
            min_ttc_row.get("timestamp_s") if min_ttc_row is not None else None
        ),
        risk_level=risk,
        primary_issue=issue,
        max_closing_speed_mps=max_closing_speed,
        estimated_reaction_distance_m=estimated_reaction_distance,
        ttc_status=ttc_status,
        ttc_reason=ttc_reason,
        min_bounding_box_clearance_m=min_clearance,
        bounding_box_clearance_status=clearance_status,
        cut_in_completed=cut_in_completed,
        lane_transition_status=lane_transition_status,
        lane_transition_start_s=lane_transition_start_s,
        lane_transition_reached_s=lane_transition_reached_s,
        target_npc_lane_id=target_npc_lane_id,
        mean_absolute_ego_speed_error_kmh=mean_ego_error,
        mean_absolute_npc_speed_error_kmh=mean_npc_error,
        collision_timestamp_raw_s=collision_timestamp_raw_s,
        simulation_start_timestamp_s=simulation_start_timestamp_s,
        collision_events=collision_events,
        collision_callback_count=collision_callback_count,
        min_ttc_metric=(
            min_ttc_row.get("ttc_metric", "ttc_s")
            if min_ttc_row is not None
            else None
        ),
        min_cut_in_ttc_s=min_cut_in_ttc,
        min_cut_in_ttc_timestamp_s=(
            min_cut_in_ttc_row.get("timestamp_s")
            if min_cut_in_ttc_row is not None
            else None
        ),
        cut_in_ttc_status=cut_in_ttc_status,
        cut_in_ttc_reason=cut_in_ttc_reason,
        bounding_box_overlap_observed=(
            any(current_overlap_values)
            if current_overlap_values
            else any(overlap_values)
            if overlap_values
            else None
        ),
        predicted_future_overlap_observed=(
            any(predicted_overlap_values) if predicted_overlap_values else None
        ),
        predicted_overlap_at_t0_observed=(
            any(predicted_overlap_at_t0_values)
            if predicted_overlap_at_t0_values
            else None
        ),
        maneuver_status=maneuver_status,
        maneuver_start_s=maneuver_start_s,
        maneuver_failure_reason=maneuver_failure_reason,
    )
