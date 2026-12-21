"""Time-to-collision calculations from relative vehicle geometry."""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Dict, Sequence, Tuple


@dataclass(frozen=True)
class CutInConflictPrediction:
    ttc_s: Any
    status: str
    reason: str
    relative_longitudinal_m: float
    relative_lateral_m: float
    relative_closing_speed_mps: float
    time_horizon_s: float


def time_to_collision(distance_m: float, closing_speed_mps: float) -> float:
    """Return TTC for positive closing speed; infinity means unavailable."""
    if distance_m < 0 or closing_speed_mps <= 0.1:
        return math.inf
    return distance_m / closing_speed_mps


def _unit(vector: Sequence[float]) -> Tuple[float, float]:
    if len(vector) != 2:
        raise ValueError("TTC vectors must be two-dimensional")
    length = math.hypot(float(vector[0]), float(vector[1]))
    if length == 0:
        return (0.0, 0.0)
    return (float(vector[0]) / length, float(vector[1]) / length)


def longitudinal_closing_speed(
    relative_position: Sequence[float],
    relative_velocity: Sequence[float],
    forward_direction: Sequence[float],
) -> float:
    """Return positive longitudinal closing speed, or zero when separating.

    Position and velocity are NPC-minus-ego vectors.
    """
    if len(relative_position) != 2 or len(relative_velocity) != 2:
        raise ValueError("TTC vectors must be two-dimensional")
    forward = _unit(forward_direction)
    if forward == (0.0, 0.0):
        return 0.0
    longitudinal_gap = (relative_position[0] * forward[0] +
                        relative_position[1] * forward[1])
    gap_rate = (relative_velocity[0] * forward[0] +
                relative_velocity[1] * forward[1])
    signed_gap_rate = gap_rate if longitudinal_gap >= 0 else -gap_rate
    return max(0.0, -signed_gap_rate)


def projected_time_to_collision(
    relative_position: Sequence[float],
    relative_velocity: Sequence[float],
    forward_direction: Sequence[float],
    right_direction: Sequence[float],
    lateral_corridor_m: float = 2.5,
) -> float:
    """Estimate longitudinal TTC only when vehicles are in a conflict corridor.

    Using Euclidean distance divided by longitudinal closing speed mixes two
    different geometric quantities. This function projects the gap onto the
    ego vehicle's forward axis and ignores TTC when lateral separation exceeds
    the configured conflict corridor. It is still a simplified surrogate, not
    a full swept-volume collision predictor.
    """
    if len(relative_position) != 2 or len(relative_velocity) != 2:
        raise ValueError("TTC vectors must be two-dimensional")
    forward = _unit(forward_direction)
    right = _unit(right_direction)
    if forward == (0.0, 0.0) or right == (0.0, 0.0):
        return math.inf
    longitudinal_gap = abs(relative_position[0] * forward[0] +
                           relative_position[1] * forward[1])
    lateral_gap = abs(relative_position[0] * right[0] +
                      relative_position[1] * right[1])
    if lateral_gap > lateral_corridor_m:
        return math.inf
    closing_speed = longitudinal_closing_speed(
        relative_position, relative_velocity, forward
    )
    return time_to_collision(longitudinal_gap, closing_speed)


def cut_in_conflict_prediction(
    relative_position: Sequence[float],
    relative_velocity: Sequence[float],
    forward_direction: Sequence[float],
    right_direction: Sequence[float],
    ego_heading_rad: float,
    npc_heading_rad: float,
    ego_length_m: float,
    ego_width_m: float,
    npc_length_m: float,
    npc_width_m: float,
    time_horizon_s: float = 15.0,
) -> CutInConflictPrediction:
    """Constant-velocity first-overlap prediction using expanded oriented rectangles.

    This is a conservative cut-in surrogate: vehicle rectangles are projected onto
    the ego forward/right axes and the NPC rectangle is Minkowski-expanded.
    It is not a swept-polygon collision detector and assumes constant heading and
    velocity over the prediction horizon.
    """
    if len(relative_position) != 2 or len(relative_velocity) != 2:
        raise ValueError("Conflict vectors must be two-dimensional")
    if any(not math.isfinite(float(value)) for value in (
        *relative_position, *relative_velocity, ego_heading_rad, npc_heading_rad,
        ego_length_m, ego_width_m, npc_length_m, npc_width_m, time_horizon_s,
    )) or time_horizon_s <= 0 or ego_length_m <= 0 or ego_width_m <= 0 or npc_length_m <= 0 or npc_width_m <= 0:
        return CutInConflictPrediction(None, "insufficient_evidence", "invalid_or_missing_geometry_or_motion", 0.0, 0.0, 0.0, time_horizon_s)

    forward = _unit(forward_direction)
    right = _unit(right_direction)
    if forward == (0.0, 0.0) or right == (0.0, 0.0):
        return CutInConflictPrediction(None, "invalid_measurement", "invalid_ego_heading", 0.0, 0.0, 0.0, time_horizon_s)

    relative_x = float(relative_position[0]) * forward[0] + float(relative_position[1]) * forward[1]
    relative_y = float(relative_position[0]) * right[0] + float(relative_position[1]) * right[1]
    relative_vx = float(relative_velocity[0]) * forward[0] + float(relative_velocity[1]) * forward[1]
    relative_vy = float(relative_velocity[0]) * right[0] + float(relative_velocity[1]) * right[1]

    ego_forward_angle = math.atan2(forward[1], forward[0])
    ego_relative_to_forward = ego_heading_rad - ego_forward_angle
    npc_relative_to_forward = npc_heading_rad - ego_forward_angle

    def projected_half(length: float, width: float, heading: float) -> Tuple[float, float]:
        return (
            length / 2.0 * abs(math.cos(heading)) + width / 2.0 * abs(math.sin(heading)),
            length / 2.0 * abs(math.sin(heading)) + width / 2.0 * abs(math.cos(heading)),
        )

    ego_hx, ego_hy = projected_half(ego_length_m, ego_width_m, ego_relative_to_forward)
    npc_hx, npc_hy = projected_half(npc_length_m, npc_width_m, npc_relative_to_forward)
    expanded_hx = ego_hx + npc_hx
    expanded_hy = ego_hy + npc_hy

    def axis_overlap_time(position: float, velocity: float, half_extent: float) -> Tuple[float, float]:
        if abs(velocity) <= 1e-9:
            if abs(position) <= half_extent:
                return (0.0, time_horizon_s)
            return (math.inf, -math.inf)
        lower = (-half_extent - position) / velocity
        upper = (half_extent - position) / velocity
        start, end = sorted((lower, upper))
        return (start, end)

    x_enter, x_exit = axis_overlap_time(relative_x, relative_vx, expanded_hx)
    y_enter, y_exit = axis_overlap_time(relative_y, relative_vy, expanded_hy)
    if math.isinf(x_enter) or math.isinf(y_enter):
        return CutInConflictPrediction(None, "no_predicted_conflict", "relative_motion_never_enters_both_vehicle_extents", relative_x, relative_y, -relative_vx, time_horizon_s)

    enter = max(0.0, x_enter, y_enter)
    exit_time = min(time_horizon_s, x_exit, y_exit)
    if enter > exit_time + 1e-9:
        return CutInConflictPrediction(None, "no_predicted_conflict", "relative_motion_misses_vehicle_extent_window", relative_x, relative_y, -relative_vx, time_horizon_s)

    closing = max(0.0, -relative_vx)
    if closing <= 1e-9 and enter > 1e-9:
        return CutInConflictPrediction(None, "no_predicted_conflict", "no_forward_closing_motion", relative_x, relative_y, closing, time_horizon_s)

    return CutInConflictPrediction(
        float(max(0.0, enter)),
        "finite",
        "constant_velocity_oriented_vehicle_overlap",
        relative_x,
        relative_y,
        closing,
        time_horizon_s,
    )
