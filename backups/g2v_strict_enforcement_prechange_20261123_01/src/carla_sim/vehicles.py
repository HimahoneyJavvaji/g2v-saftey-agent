"""Vehicle spawning helpers."""
from __future__ import annotations

import hashlib
import json
import math
from collections import Counter
from dataclasses import dataclass
from typing import Any, Tuple


MIN_SPAWN_SEPARATION_M = 2.0


class SpawnPairValidationError(RuntimeError):
    """A categorized failure to build or resolve a feasible spawn pair."""

    def __init__(
        self,
        category: str,
        reason: str,
        diagnostics: Any = None,
    ) -> None:
        super().__init__(reason)
        self.category = category
        self.reason = reason
        self.diagnostics = diagnostics or {}

    def as_dict(self) -> dict:
        return {
            "category": self.category,
            "reason": self.reason,
            "diagnostics": self.diagnostics,
        }


@dataclass(frozen=True)
class SpawnPairCandidate:
    pair_id: str
    ego_waypoint: Any
    npc_lane_waypoint: Any
    ego_transform: Any
    validation_signature: Tuple[float, ...]


@dataclass(frozen=True)
class SpawnPairPool:
    map_name: str
    pool_id: str
    pairs: Tuple[SpawnPairCandidate, ...]
    maximum_initial_distance_m: float
    maximum_route_length_m: float
    diagnostics: Any

    def as_dict(self) -> dict:
        return {
            "map_name": self.map_name,
            "pool_id": self.pool_id,
            "pair_count": len(self.pairs),
            "maximum_initial_distance_m": self.maximum_initial_distance_m,
            "maximum_route_length_m": self.maximum_route_length_m,
            "pair_ids": [pair.pair_id for pair in self.pairs],
            "diagnostics": self.diagnostics,
        }


def is_driving_waypoint(waypoint: Any) -> bool:
    """Return whether a waypoint is a CARLA driving lane."""
    return waypoint is not None and str(waypoint.lane_type).lower().find("driving") >= 0


def _forward_xy(waypoint: Any) -> Tuple[float, float]:
    forward = waypoint.transform.get_forward_vector()
    magnitude = (forward.x * forward.x + forward.y * forward.y) ** 0.5
    if magnitude == 0:
        raise RuntimeError("Waypoint has an invalid forward direction")
    return forward.x / magnitude, forward.y / magnitude


def waypoints_same_direction(first: Any, second: Any) -> bool:
    """Return whether two waypoint forward vectors point to the same half-plane."""
    first_forward = _forward_xy(first)
    second_forward = _forward_xy(second)
    return (
        first_forward[0] * second_forward[0]
        + first_forward[1] * second_forward[1]
    ) > 0.0


def lane_offset(waypoint: Any, offset: int, reference: Any = None) -> Any:
    """Move across adjacent driving lanes without crossing road sections."""
    current = waypoint
    if not is_driving_waypoint(current):
        raise RuntimeError("Starting waypoint is not a driving lane")
    step = 1 if offset >= 0 else -1
    for _ in range(abs(offset)):
        current = current.get_right_lane() if step > 0 else current.get_left_lane()
        if not is_driving_waypoint(current):
            raise RuntimeError(f"Could not resolve driving lane offset {offset}")
        if current.road_id != waypoint.road_id:
            raise RuntimeError("Lane offset crossed to another road section")
        if reference is not None and current.road_id != reference.road_id:
            raise RuntimeError("Lane offset is not compatible with the reference waypoint")
    return current

def adjacent_driving_lane(waypoint, reference):
    """Return a compatible adjacent driving lane.

    Lane IDs do not reliably indicate travel direction, so a candidate
    must also point in the same direction as the reference waypoint.
    """
    if not is_driving_waypoint(waypoint):
        raise RuntimeError("Base waypoint is not a driving lane")
    reference = reference or waypoint

    candidates = [
        waypoint.get_left_lane(),
        waypoint.get_right_lane(),
    ]

    for candidate in candidates:
        if candidate is None:
            continue

        if not is_driving_waypoint(candidate):
            continue

        if candidate.road_id != waypoint.road_id:
            continue

        if candidate.section_id != waypoint.section_id:
            continue

        if not waypoints_same_direction(reference, candidate):
            continue

        return candidate

    raise RuntimeError(
        "Could not resolve a same-direction adjacent driving lane"
    )


def waypoint_ahead(waypoint: Any, distance_m: float, reference: Any) -> Any:
    """Resolve a same-direction waypoint ahead by the requested lane distance."""
    if distance_m <= 0:
        raise ValueError("NPC ahead distance must be positive")
    if not is_driving_waypoint(waypoint):
        raise RuntimeError("NPC base waypoint is not a driving lane")
    if not waypoints_same_direction(reference, waypoint):
        raise RuntimeError("NPC lane does not follow the ego travel direction")

    reference_forward = _forward_xy(reference)
    candidates = []
    for candidate in waypoint.next(distance_m):
        if not is_driving_waypoint(candidate):
            continue
        if (
            candidate.road_id != waypoint.road_id
            or candidate.section_id != waypoint.section_id
        ):
            continue
        if not waypoints_same_direction(reference, candidate):
            continue

        start = waypoint.transform.location
        end = candidate.transform.location
        longitudinal_distance = (
            (end.x - start.x) * reference_forward[0]
            + (end.y - start.y) * reference_forward[1]
        )
        if longitudinal_distance > 0:
            candidates.append((abs(longitudinal_distance - distance_m), candidate))

    if not candidates:
        raise RuntimeError(
            "Could not resolve a same-section NPC waypoint ahead of the ego"
        )
    return min(candidates, key=lambda item: item[0])[1]


def _waypoint_identity(waypoint: Any) -> Tuple[int, int, int]:
    return (
        int(waypoint.road_id),
        int(waypoint.section_id),
        int(waypoint.lane_id),
    )


def _is_junction(waypoint: Any) -> bool:
    return bool(getattr(waypoint, "is_junction", False))


def _lanes_are_adjacent(first: Any, second: Any) -> bool:
    if (
        first.road_id != second.road_id
        or first.section_id != second.section_id
        or not waypoints_same_direction(first, second)
    ):
        return False
    for candidate in (first.get_left_lane(), first.get_right_lane()):
        if (
            is_driving_waypoint(candidate)
            and _waypoint_identity(candidate) == _waypoint_identity(second)
            and waypoints_same_direction(first, candidate)
        ):
            return True
    return False


def _same_lane_successor(waypoint: Any, distance_m: float) -> Any:
    identity = _waypoint_identity(waypoint)
    if _is_junction(waypoint):
        raise RuntimeError("Route reaches a junction before the cut-in maneuver")
    candidates = [
        candidate
        for candidate in waypoint.next(distance_m)
        if (
            is_driving_waypoint(candidate)
            and _waypoint_identity(candidate) == identity
            and not _is_junction(candidate)
            and waypoints_same_direction(waypoint, candidate)
        )
    ]
    if len(candidates) != 1:
        raise RuntimeError(
            "Adjacent-lane route terminates or branches before the cut-in maneuver"
        )
    return candidates[0]


def validate_adjacent_lane_route(
    ego_waypoint: Any,
    npc_waypoint: Any,
    distance_m: float,
    step_m: float = 4.0,
) -> None:
    """Require two adjacent, same-direction lanes to remain connected ahead."""
    if distance_m < 0:
        raise ValueError("Route lookahead distance must not be negative")
    if step_m <= 0:
        raise ValueError("Route lookahead step must be positive")
    if (
        not is_driving_waypoint(ego_waypoint)
        or not is_driving_waypoint(npc_waypoint)
        or not _lanes_are_adjacent(ego_waypoint, npc_waypoint)
    ):
        raise RuntimeError("Spawn lanes are not adjacent same-direction driving lanes")
    if _is_junction(ego_waypoint) or _is_junction(npc_waypoint):
        raise RuntimeError("Spawn pair is too close to a junction")

    ego_current = ego_waypoint
    npc_current = npc_waypoint
    remaining = float(distance_m)
    while remaining > 1e-9:
        advance = min(step_m, remaining)
        ego_current = _same_lane_successor(ego_current, advance)
        npc_current = _same_lane_successor(npc_current, advance)
        if not _lanes_are_adjacent(ego_current, npc_current):
            raise RuntimeError(
                "Adjacent driving lanes diverge before the cut-in maneuver"
            )
        remaining -= advance


def validate_spawn_ahead(ego_transform: Any, npc_transform: Any) -> float:
    """Require the NPC spawn to face with and lie ahead of the ego."""
    ego_forward = ego_transform.get_forward_vector()
    npc_forward = npc_transform.get_forward_vector()
    ego_magnitude = (ego_forward.x ** 2 + ego_forward.y ** 2) ** 0.5
    npc_magnitude = (npc_forward.x ** 2 + npc_forward.y ** 2) ** 0.5
    if ego_magnitude == 0 or npc_magnitude == 0:
        raise RuntimeError("Vehicle spawn has an invalid forward direction")

    direction_dot = (
        ego_forward.x * npc_forward.x + ego_forward.y * npc_forward.y
    ) / (ego_magnitude * npc_magnitude)
    if direction_dot <= 0:
        raise RuntimeError("NPC spawn heading opposes the ego direction")

    relative_x = npc_transform.location.x - ego_transform.location.x
    relative_y = npc_transform.location.y - ego_transform.location.y
    longitudinal_gap = (
        relative_x * ego_forward.x + relative_y * ego_forward.y
    ) / ego_magnitude
    if longitudinal_gap <= 0:
        raise RuntimeError("NPC must spawn ahead of the ego")
    return longitudinal_gap


def transform_from_waypoint(carla: Any, waypoint: Any, z_offset: float = 0.5) -> Any:
    """Create a spawn transform slightly above a map waypoint."""
    if not is_driving_waypoint(waypoint):
        raise RuntimeError("Cannot create a vehicle transform from a non-driving waypoint")
    location = waypoint.transform.location
    return carla.Transform(
        carla.Location(location.x, location.y, location.z + z_offset),
        waypoint.transform.rotation,
    )


def vehicle_blueprint(world: Any, pattern: str) -> Any:
    blueprints = world.get_blueprint_library().filter(pattern)
    if not blueprints:
        raise RuntimeError(f"No CARLA vehicle blueprint matched {pattern}")
    return blueprints[0]


def spawn_vehicle(world: Any, pattern: str, transform: Any) -> Any:
    actor = world.try_spawn_actor(vehicle_blueprint(world, pattern), transform)
    if actor is None:
        raise RuntimeError(f"Could not spawn vehicle {pattern}")
    return actor


def validate_spawn_separation(ego_transform: Any, npc_transform: Any) -> None:
    """Reject overlapping or degenerate horizontal vehicle spawn locations."""
    dx = ego_transform.location.x - npc_transform.location.x
    dy = ego_transform.location.y - npc_transform.location.y
    separation = (dx * dx + dy * dy) ** 0.5
    if separation < MIN_SPAWN_SEPARATION_M:
        raise RuntimeError(f"Vehicle spawn locations are too close: {separation:.2f} m")


def validate_spawn_transform(transform: Any) -> None:
    """Reject non-finite spawn transforms or transforms without a heading."""
    location = transform.location
    rotation = transform.rotation
    values = (
        location.x,
        location.y,
        location.z,
        rotation.pitch,
        rotation.yaw,
        rotation.roll,
    )
    if any(not math.isfinite(float(value)) for value in values):
        raise RuntimeError("Vehicle spawn transform contains a non-finite value")
    forward = transform.get_forward_vector()
    if not all(math.isfinite(float(value)) for value in (forward.x, forward.y)):
        raise RuntimeError("Vehicle spawn transform has a non-finite heading")
    if math.hypot(float(forward.x), float(forward.y)) <= 1e-12:
        raise RuntimeError("Vehicle spawn transform has an invalid heading")


def _failure(category: str, reason: Exception) -> SpawnPairValidationError:
    return SpawnPairValidationError(category, str(reason))


def build_spawn_pair_pool(
    world_map: Any,
    carla: Any,
    ego_lane: int,
    npc_lane: int,
    maximum_initial_distance_m: float,
    maximum_route_length_m: float,
) -> SpawnPairPool:
    """Build the common pool after validating the worst configured cut-in route."""
    spawn_points = world_map.get_spawn_points()
    if len(spawn_points) < 2:
        raise SpawnPairValidationError(
            "insufficient_spawn_points",
            "CARLA map does not provide two spawn points",
            {"spawn_points_examined": len(spawn_points)},
        )
    if npc_lane - ego_lane != 1:
        raise SpawnPairValidationError(
            "unsupported_lane_pair",
            "Only the next adjacent NPC lane is supported",
        )
    if maximum_initial_distance_m <= 0 or maximum_route_length_m <= 0:
        raise ValueError("Spawn-pair distance limits must be positive")

    pairs = []
    rejections = Counter()
    last_reasons = {}
    for spawn_index, spawn_point in enumerate(spawn_points):
        try:
            base_waypoint = world_map.get_waypoint(
                spawn_point.location,
                project_to_road=True,
            )
            ego_waypoint = lane_offset(
                base_waypoint,
                ego_lane - 1,
                base_waypoint,
            )
        except (RuntimeError, AttributeError) as error:
            rejections["ego_lane_unavailable"] += 1
            last_reasons["ego_lane_unavailable"] = str(error)
            continue

        try:
            npc_lane_waypoint = lane_offset(
                ego_waypoint,
                npc_lane - ego_lane,
                ego_waypoint,
            )
            if not waypoints_same_direction(
                ego_waypoint,
                npc_lane_waypoint,
            ):
                raise RuntimeError(
                    "Configured NPC lane opposes the ego travel direction"
                )
            npc_waypoint = waypoint_ahead(
                npc_lane_waypoint,
                maximum_initial_distance_m,
                ego_waypoint,
            )
        except (RuntimeError, ValueError, AttributeError) as error:
            rejections["adjacent_lane_or_npc_route_unavailable"] += 1
            last_reasons["adjacent_lane_or_npc_route_unavailable"] = str(error)
            continue

        try:
            validate_adjacent_lane_route(
                ego_waypoint,
                npc_waypoint,
                maximum_route_length_m,
            )
        except (RuntimeError, ValueError, AttributeError) as error:
            rejections["route_infeasible"] += 1
            last_reasons["route_infeasible"] = str(error)
            continue

        try:
            ego_transform = transform_from_waypoint(carla, ego_waypoint)
            npc_transform = transform_from_waypoint(carla, npc_waypoint)
            validate_spawn_transform(ego_transform)
            validate_spawn_transform(npc_transform)
            validate_spawn_ahead(ego_transform, npc_transform)
            validate_spawn_separation(ego_transform, npc_transform)
        except (RuntimeError, ValueError, AttributeError, TypeError) as error:
            rejections["invalid_spawn_transform_or_separation"] += 1
            last_reasons["invalid_spawn_transform_or_separation"] = str(error)
            continue

        identity = _waypoint_identity(ego_waypoint)
        npc_identity = _waypoint_identity(npc_waypoint)
        pair_id = (
            f"spawn-{spawn_index:04d}-"
            f"r{identity[0]}-s{identity[1]}-e{identity[2]}-n{npc_identity[2]}"
        )
        pairs.append(
            SpawnPairCandidate(
                pair_id=pair_id,
                ego_waypoint=ego_waypoint,
                npc_lane_waypoint=npc_lane_waypoint,
                ego_transform=ego_transform,
                validation_signature=tuple(
                    round(float(value), 2)
                    for value in (
                        ego_transform.location.x,
                        ego_transform.location.y,
                        ego_transform.location.z,
                        ego_transform.rotation.yaw,
                        npc_transform.location.x,
                        npc_transform.location.y,
                        npc_transform.location.z,
                        npc_transform.rotation.yaw,
                    )
                ),
            )
        )

    diagnostics = {
        "spawn_points_examined": len(spawn_points),
        "valid_pair_count": len(pairs),
        "rejected_by_category": dict(sorted(rejections.items())),
        "last_rejection_reason_by_category": dict(sorted(last_reasons.items())),
    }
    if not pairs:
        raise SpawnPairValidationError(
            "no_feasible_spawn_pairs",
            "No spawn pair meets the common adjacent-lane, route, transform, "
            "and separation constraints",
            diagnostics,
        )

    normalized_map_name = (
        str(world_map.name).replace("\\", "/").rstrip("/").split("/")[-1]
    )
    pool_inputs = {
        "map_name": normalized_map_name,
        "maximum_initial_distance_m": float(maximum_initial_distance_m),
        "maximum_route_length_m": float(maximum_route_length_m),
        "pairs": [
            {"pair_id": pair.pair_id, "signature": pair.validation_signature}
            for pair in pairs
        ],
    }
    pool_id = hashlib.sha256(
        json.dumps(pool_inputs, sort_keys=True).encode("utf-8")
    ).hexdigest()[:16]
    return SpawnPairPool(
        map_name=str(world_map.name),
        pool_id=pool_id,
        pairs=tuple(pairs),
        maximum_initial_distance_m=float(maximum_initial_distance_m),
        maximum_route_length_m=float(maximum_route_length_m),
        diagnostics=diagnostics,
    )


def resolve_spawn_pair(
    pair: SpawnPairCandidate,
    scenario: Any,
    carla: Any,
    route_lookahead_m: float,
) -> Tuple[Any, Any, Any]:
    """Resolve and revalidate the scenario-specific NPC transform from a pool pair."""
    try:
        npc_waypoint = waypoint_ahead(
            pair.npc_lane_waypoint,
            float(scenario.initial_distance_m),
            pair.ego_waypoint,
        )
        validate_adjacent_lane_route(
            pair.ego_waypoint,
            npc_waypoint,
            route_lookahead_m,
        )
        npc_transform = transform_from_waypoint(carla, npc_waypoint)
        validate_spawn_transform(pair.ego_transform)
        validate_spawn_transform(npc_transform)
        validate_spawn_ahead(pair.ego_transform, npc_transform)
        validate_spawn_separation(pair.ego_transform, npc_transform)
    except (RuntimeError, ValueError, AttributeError, TypeError) as error:
        raise _failure("scenario_spawn_pair_infeasible", error) from error
    return pair.ego_waypoint, npc_waypoint, npc_transform
