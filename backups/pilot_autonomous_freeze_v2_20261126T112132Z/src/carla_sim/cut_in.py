"""Simple reproducible cut-in controller."""
from __future__ import annotations

import math
from typing import Any, Tuple

from .vehicles import is_driving_waypoint, waypoints_same_direction


def kmh_to_mps(value: float) -> float:
    return value / 3.6


def traffic_manager_speed_difference(target_speed_kmh: float, speed_limit_kmh: float) -> float:
    """Convert an absolute target speed to CARLA TM's speed-limit percentage.

    CARLA expects a percentage difference from the road speed limit, not an
    arbitrary linear transform of the requested speed. Values are clamped to
    the documented practical range [-100, 100].
    """
    if speed_limit_kmh <= 0:
        raise ValueError("speed_limit_kmh must be positive")
    return max(-100.0, min(100.0, 100.0 * (1.0 - target_speed_kmh / speed_limit_kmh)))


def _steering_toward(vehicle: Any, waypoint: Any) -> float:
    transform = vehicle.get_transform()
    location = vehicle.get_location()
    target = waypoint.transform.location
    direction_x, direction_y = target.x - location.x, target.y - location.y
    forward = transform.get_forward_vector()
    angle = math.atan2(forward.x * direction_y - forward.y * direction_x, forward.x * direction_x + forward.y * direction_y)
    return max(-1.0, min(1.0, angle / math.radians(45.0)))


def _next_waypoint(
    waypoint: Any,
    distance_m: float = 4.0,
    expected_identity: Any = None,
    reject_junction: bool = False,
) -> Any:
    next_waypoints = waypoint.next(distance_m)
    if expected_identity is not None or reject_junction:
        next_waypoints = [
            candidate
            for candidate in next_waypoints
            if (
                is_driving_waypoint(candidate)
                and waypoints_same_direction(waypoint, candidate)
                and not (reject_junction and getattr(candidate, "is_junction", False))
            )
        ]
        if len(next_waypoints) > 1 and expected_identity is not None:
            same_lane_id = [
                candidate
                for candidate in next_waypoints
                if candidate.lane_id == expected_identity[2]
            ]
            if len(same_lane_id) == 1:
                next_waypoints = same_lane_id
        if len(next_waypoints) != 1:
            raise RuntimeError(
                "No unique compatible successor exists on the target lane"
            )
    return next_waypoints[0] if next_waypoints else waypoint


def _waypoint_identity(waypoint: Any) -> Tuple[int, int, int]:
    return (
        int(waypoint.road_id),
        int(waypoint.section_id),
        int(waypoint.lane_id),
    )


def _lane_toward(
    waypoint: Any,
    target_waypoint: Any,
    target_lane_side: Any = None,
) -> Any:
    target_identity = _waypoint_identity(target_waypoint)
    current_identity = _waypoint_identity(waypoint)
    if current_identity == target_identity:
        return waypoint
    if (
        getattr(waypoint, "is_junction", False)
        or getattr(target_waypoint, "is_junction", False)
    ):
        raise RuntimeError("Cannot resolve a cut-in lane through a junction")
    if target_lane_side not in {None, "left", "right"}:
        raise ValueError("target_lane_side must be 'left', 'right', or None")
    if target_lane_side == "left":
        candidates = [waypoint.get_left_lane()]
    elif target_lane_side == "right":
        candidates = [waypoint.get_right_lane()]
    else:
        candidates = [waypoint.get_left_lane(), waypoint.get_right_lane()]
    candidates = [
        candidate
        for candidate in candidates
        if (
            is_driving_waypoint(candidate)
            and _waypoint_identity(candidate) == target_identity
            and waypoints_same_direction(target_waypoint, candidate)
            and not getattr(candidate, "is_junction", False)
        )
    ]
    if len(candidates) != 1:
        raise RuntimeError(
            "Target lane is not the adjacent driving lane on the validated side"
        )
    return candidates[0]


def transition_maneuver_status(status: str, event: str) -> str:
    valid_statuses = {"not_started", "in_progress", "completed", "failed"}
    if status not in valid_statuses:
        raise ValueError("Unknown cut-in maneuver status: " + status)
    if event not in {"trigger", "complete", "fail"}:
        raise ValueError("Unknown cut-in maneuver event: " + event)
    if status in {"completed", "failed"}:
        return status
    if event == "fail":
        return "failed"
    if event == "trigger" and status == "not_started":
        return "in_progress"
    if event == "complete" and status == "in_progress":
        return "completed"
    return status


def cut_in_path_entry_status(
    npc_waypoint: Any,
    ego_waypoint: Any,
    target_waypoint: Any,
    transition_started: bool,
    relative_longitudinal_m: Any,
    maximum_gap_m: float,
    relative_lateral_m: Any = None,
    target_lane_width_m: Any = None,
) -> str:
    """Classify entry into the target lane at the NPC's longitudinal position."""
    if target_waypoint is None:
        return "not_in_target_path"
    npc_identity = _waypoint_identity(npc_waypoint)
    if npc_identity != _waypoint_identity(target_waypoint):
        return "not_in_target_path"
    if not transition_started:
        return "lane_transition_not_observed"
    if (
        not isinstance(relative_longitudinal_m, (int, float))
        or not math.isfinite(float(relative_longitudinal_m))
    ):
        return "insufficient_position_evidence"
    if relative_longitudinal_m <= 0:
        return "npc_not_ahead"
    if relative_longitudinal_m > maximum_gap_m:
        return "gap_exceeds_initial_distance"
    if target_lane_width_m is not None:
        if (
            not isinstance(relative_lateral_m, (int, float))
            or not math.isfinite(float(relative_lateral_m))
            or not isinstance(target_lane_width_m, (int, float))
            or not math.isfinite(float(target_lane_width_m))
            or target_lane_width_m <= 0
        ):
            return "insufficient_lateral_position_evidence"
        if abs(float(relative_lateral_m)) > float(target_lane_width_m) / 2.0:
            return "outside_target_lane_geometry"
    return "entered_ego_path"


def longitudinal_control(target_speed_mps: float, current_speed_mps: float) -> tuple:
    """Return bounded throttle/brake commands for a requested speed."""
    speed_error = target_speed_mps - current_speed_mps
    if speed_error >= 0:
        return (max(0.0, min(0.9, 0.45 + speed_error * 0.12)), 0.0)
    return (0.0, max(0.0, min(1.0, -speed_error * 0.12)))


def apply_lane_following_control(vehicle: Any, world_map: Any, target_speed_mps: float) -> None:
    current_waypoint = world_map.get_waypoint(vehicle.get_location(), project_to_road=True)
    target_waypoint = _next_waypoint(current_waypoint)
    control = vehicle.get_control()
    speed = math.hypot(vehicle.get_velocity().x, vehicle.get_velocity().y)
    control.throttle, control.brake = longitudinal_control(target_speed_mps, speed)
    control.steer = _steering_toward(vehicle, target_waypoint)
    vehicle.apply_control(control)


def _apply_emergency_stop(vehicle: Any) -> None:
    control = vehicle.get_control()
    control.throttle = 0.0
    control.brake = 1.0
    control.steer = 0.0
    vehicle.apply_control(control)


def apply_npc_control(
    npc: Any,
    world_map: Any,
    target_speed_mps: float,
    elapsed_s: float,
    cut_in_time_s: float,
    target_waypoint: Any,
    maneuver_status: str = "not_started",
    target_lane_side: Any = None,
) -> Tuple[str, Any]:
    if maneuver_status == "failed":
        _apply_emergency_stop(npc)
        return "failed", "maneuver_already_failed"
    if maneuver_status == "completed":
        apply_lane_following_control(npc, world_map, target_speed_mps)
        return "completed", None

    try:
        current_waypoint = world_map.get_waypoint(
            npc.get_location(),
            project_to_road=True,
        )
        if getattr(current_waypoint, "is_junction", False):
            raise RuntimeError("NPC reached a junction before cut-in completion")

        if elapsed_s < cut_in_time_s:
            lane_waypoint = current_waypoint
            expected_identity = _waypoint_identity(current_waypoint)
            maneuver_state = "not_started"
        else:
            if target_waypoint is None:
                raise RuntimeError(
                    "Could not resolve the ego lane at the NPC's current position"
                )
            target_identity = _waypoint_identity(target_waypoint)
            if _waypoint_identity(current_waypoint) == target_identity:
                if maneuver_status == "not_started":
                    raise RuntimeError(
                        "NPC was already in the target lane before the maneuver"
                    )
                lane_waypoint = current_waypoint
            else:
                lane_waypoint = _lane_toward(
                    current_waypoint,
                    target_waypoint,
                    target_lane_side,
                )
            expected_identity = target_identity
            maneuver_state = "in_progress"

        next_waypoint = _next_waypoint(
            lane_waypoint,
            expected_identity=expected_identity,
            reject_junction=True,
        )
        control = npc.get_control()
        speed = math.hypot(npc.get_velocity().x, npc.get_velocity().y)
        control.throttle, control.brake = longitudinal_control(
            target_speed_mps,
            speed,
        )
        control.steer = _steering_toward(npc, next_waypoint)
        npc.apply_control(control)
        return maneuver_state, None
    except RuntimeError as error:
        _apply_emergency_stop(npc)
        return "failed", str(error)
