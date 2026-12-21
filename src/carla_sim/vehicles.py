"""Vehicle spawning helpers."""
from __future__ import annotations

import hashlib
import json
import math
from collections import Counter
from dataclasses import dataclass
from typing import Any, Dict, Optional, Tuple

from src.scenario.feasibility import (
    MIN_CUT_IN_GAP_M,
    predicted_cut_in_gap_m,
)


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
    npc_lane_side: str
    ego_transform: Any
    validation_signature: Tuple[float, ...]
    route_signature: Tuple[Any, ...]


@dataclass(frozen=True)
class SpawnPairPool:
    map_name: str
    pool_id: str
    pairs: Tuple[SpawnPairCandidate, ...]
    maximum_initial_distance_m: float
    maximum_route_length_m: float
    waypoint_spacing_m: float
    diagnostics: Any
    fingerprint: Dict[str, Any]

    def as_dict(self) -> dict:
        return {
            "map_name": self.map_name,
            "pool_id": self.pool_id,
            "pair_count": len(self.pairs),
            "maximum_initial_distance_m": self.maximum_initial_distance_m,
            "maximum_route_length_m": self.maximum_route_length_m,
            "validated_corridor_length_m": (
                self.maximum_initial_distance_m + self.maximum_route_length_m
            ),
            "waypoint_spacing_m": self.waypoint_spacing_m,
            "pair_ids": [pair.pair_id for pair in self.pairs],
            "diagnostics": self.diagnostics,
            "fingerprint": self.fingerprint,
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
    """Return whether waypoint headings agree within 45 degrees."""
    first_forward = _forward_xy(first)
    second_forward = _forward_xy(second)
    return (
        first_forward[0] * second_forward[0]
        + first_forward[1] * second_forward[1]
    ) >= math.sqrt(0.5)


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
    if _is_junction(waypoint):
        raise RuntimeError("NPC base waypoint is inside a junction")
    if not waypoints_same_direction(reference, waypoint):
        raise RuntimeError("NPC lane does not follow the ego travel direction")

    candidates = []
    for candidate in waypoint.next(distance_m):
        if not is_driving_waypoint(candidate):
            continue
        if _is_junction(candidate):
            continue
        candidates.append(candidate)

    if not candidates:
        raise RuntimeError(
            "Could not resolve a non-junction NPC waypoint ahead of the ego"
        )
    same_lane_id = [
        candidate
        for candidate in candidates
        if candidate.lane_id == waypoint.lane_id
    ]
    if len(same_lane_id) == 1:
        return same_lane_id[0]
    if len(candidates) != 1:
        raise RuntimeError(
            "NPC route is ambiguous at the requested ahead distance"
        )
    return candidates[0]


def _waypoint_identity(waypoint: Any) -> Tuple[int, int, int]:
    return (
        int(waypoint.road_id),
        int(waypoint.section_id),
        int(waypoint.lane_id),
    )


def _is_junction(waypoint: Any) -> bool:
    return bool(getattr(waypoint, "is_junction", False))


def _adjacent_lane_side(first: Any, second: Any) -> Optional[str]:
    if not waypoints_same_direction(first, second):
        return None
    matches = []
    for side, candidate in (
        ("left", first.get_left_lane()),
        ("right", first.get_right_lane()),
    ):
        if (
            is_driving_waypoint(candidate)
            and _waypoint_identity(candidate) == _waypoint_identity(second)
            and waypoints_same_direction(first, candidate)
            and not _is_junction(candidate)
        ):
            matches.append(side)
    return matches[0] if len(matches) == 1 else None


def _lanes_are_adjacent(first: Any, second: Any) -> bool:
    return _adjacent_lane_side(first, second) is not None


def _same_lane_successor(waypoint: Any, distance_m: float) -> Any:
    if _is_junction(waypoint):
        raise RuntimeError("Route reaches a junction before the cut-in maneuver")
    successors = waypoint.next(distance_m)
    candidates = [
        candidate
        for candidate in successors
        if (
            is_driving_waypoint(candidate)
            and not _is_junction(candidate)
            and waypoints_same_direction(waypoint, candidate)
        )
    ]
    if len(candidates) > 1:
        same_lane_id = [
            candidate
            for candidate in candidates
            if candidate.lane_id == waypoint.lane_id
        ]
        if len(same_lane_id) == 1:
            candidates = same_lane_id
    if len(candidates) != 1:
        if not candidates and any(_is_junction(item) for item in successors):
            raise RuntimeError("Route reaches a junction before the cut-in maneuver")
        raise RuntimeError(
            "Adjacent-lane route terminates or branches before the cut-in maneuver"
        )
    return candidates[0]


def validate_adjacent_lane_route(
    ego_waypoint: Any,
    npc_waypoint: Any,
    distance_m: float,
    step_m: float = 2.0,
) -> Tuple[Any, ...]:
    """Require aligned adjacent lanes to remain continuous outside junctions.

    Road and section IDs may change at a continuous map boundary. Route
    continuity is established by CARLA's successive waypoints, heading, lane
    type, junction status, and direct lateral adjacency instead.
    """
    if distance_m < 0:
        raise ValueError("Route lookahead distance must not be negative")
    if step_m <= 0:
        raise ValueError("Route lookahead step must be positive")
    if not is_driving_waypoint(ego_waypoint) or not is_driving_waypoint(
        npc_waypoint
    ):
        raise RuntimeError("Spawn lanes are not adjacent same-direction driving lanes")
    route_side = _adjacent_lane_side(ego_waypoint, npc_waypoint)
    if route_side is None:
        raise RuntimeError("Spawn lanes are not adjacent same-direction driving lanes")
    if _is_junction(ego_waypoint) or _is_junction(npc_waypoint):
        raise RuntimeError("Spawn pair is too close to a junction")

    ego_current = ego_waypoint
    npc_current = npc_waypoint
    remaining = float(distance_m)
    route_signature = [
        (
            _route_waypoint_signature(ego_current),
            _route_waypoint_signature(npc_current),
        )
    ]
    while remaining > 1e-9:
        advance = min(step_m, remaining)
        ego_current = _same_lane_successor(ego_current, advance)
        npc_current = _same_lane_successor(npc_current, advance)
        if _adjacent_lane_side(ego_current, npc_current) != route_side:
            raise RuntimeError(
                "Adjacent driving lanes diverge before the cut-in maneuver"
            )
        route_signature.append(
            (
                _route_waypoint_signature(ego_current),
                _route_waypoint_signature(npc_current),
            )
        )
        remaining -= advance
    return tuple(route_signature)


def _route_waypoint_signature(waypoint: Any) -> Tuple[Any, ...]:
    location = waypoint.transform.location
    return (
        _waypoint_identity(waypoint),
        round(float(getattr(waypoint, "s", 0.0)), 2),
        round(float(location.x), 2),
        round(float(location.y), 2),
        round(float(location.z), 2),
    )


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


def select_spawn_pair(pool: SpawnPairPool, run_seed: int) -> SpawnPairCandidate:
    if not pool.pairs:
        raise SpawnPairValidationError(
            "empty_spawn_pair_pool",
            "Cannot select a spawn pair from an empty validated pool",
        )
    return pool.pairs[int(run_seed) % len(pool.pairs)]


def _topology_record(waypoint: Any) -> Dict[str, Any]:
    if waypoint is None:
        return None
    location = waypoint.transform.location
    rotation = waypoint.transform.rotation
    return {
        "road_id": int(waypoint.road_id),
        "section_id": int(waypoint.section_id),
        "lane_id": int(waypoint.lane_id),
        "s_m": round(float(getattr(waypoint, "s", 0.0)), 3),
        "lane_type": str(waypoint.lane_type),
        "is_junction": _is_junction(waypoint),
        "forward_xy": tuple(round(value, 6) for value in _forward_xy(waypoint)),
        "location_world_m": (
            round(float(location.x), 3),
            round(float(location.y), 3),
            round(float(location.z), 3),
        ),
        "rotation_world_deg": (
            round(float(rotation.pitch), 3),
            round(float(rotation.yaw), 3),
            round(float(rotation.roll), 3),
        ),
    }


def _json_compatible(value: Any) -> Any:
    if isinstance(value, tuple):
        return [_json_compatible(item) for item in value]
    if isinstance(value, list):
        return [_json_compatible(item) for item in value]
    if isinstance(value, dict):
        return {
            key: _json_compatible(item)
            for key, item in value.items()
        }
    return value


def build_spawn_pair_pool(
    world_map: Any,
    carla: Any,
    ego_lane: int,
    npc_lane: int,
    maximum_initial_distance_m: float,
    maximum_route_length_m: float,
    waypoint_spacing_m: float = 2.0,
) -> SpawnPairPool:
    """Build a deterministic shared pool from driving-lane topology."""
    if not hasattr(world_map, "generate_waypoints"):
        raise SpawnPairValidationError(
            "waypoint_generation_unavailable",
            "CARLA map does not expose generate_waypoints(spacing)",
        )
    if npc_lane - ego_lane != 1:
        raise SpawnPairValidationError(
            "unsupported_lane_pair",
            "The configured lane relationship must remain one adjacent lane",
        )
    if (
        maximum_initial_distance_m <= 0
        or maximum_route_length_m <= 0
        or waypoint_spacing_m <= 0
    ):
        raise ValueError("Spawn-pair distance limits must be positive")

    try:
        waypoints = list(world_map.generate_waypoints(float(waypoint_spacing_m)))
    except (RuntimeError, TypeError, ValueError) as error:
        raise SpawnPairValidationError(
            "waypoint_generation_failed",
            "Could not enumerate CARLA driving-lane waypoints: {}".format(error),
        ) from error
    waypoints.sort(
        key=lambda waypoint: (
            int(waypoint.road_id),
            int(waypoint.section_id),
            int(waypoint.lane_id),
            round(float(getattr(waypoint, "s", 0.0)), 3),
            round(float(waypoint.transform.location.x), 3),
            round(float(waypoint.transform.location.y), 3),
            round(float(waypoint.transform.location.z), 3),
        )
    )

    pairs = []
    seen_pair_ids = set()
    rejections = Counter()
    rejection_samples = {}
    examined_lane_sides = 0
    max_samples_per_category = 5

    def reject(category, reason, ego_waypoint, candidate, side):
        rejections[category] += 1
        samples = rejection_samples.setdefault(category, [])
        if len(samples) >= max_samples_per_category:
            return
        samples.append(
            {
                "reason": str(reason),
                "side": side,
                "ego_waypoint": _topology_record(ego_waypoint),
                "adjacent_waypoint": (
                    _topology_record(candidate) if candidate is not None else None
                ),
            }
        )

    for ego_waypoint in waypoints:
        if not is_driving_waypoint(ego_waypoint) or _is_junction(ego_waypoint):
            continue
        for side in ("left", "right"):
            examined_lane_sides += 1
            candidate = (
                ego_waypoint.get_left_lane()
                if side == "left"
                else ego_waypoint.get_right_lane()
            )
            if candidate is None:
                reject(
                    "adjacent_lane_unavailable",
                    "No waypoint exists on the {} side".format(side),
                    ego_waypoint,
                    None,
                    side,
                )
                continue
            if not is_driving_waypoint(candidate):
                reject(
                    "adjacent_lane_not_driving",
                    "Adjacent lane type is {}".format(candidate.lane_type),
                    ego_waypoint,
                    candidate,
                    side,
                )
                continue
            if _is_junction(candidate):
                reject(
                    "junction_at_spawn",
                    "Adjacent waypoint is inside a junction",
                    ego_waypoint,
                    candidate,
                    side,
                )
                continue
            if not waypoints_same_direction(ego_waypoint, candidate):
                reject(
                    "opposing_direction",
                    "Adjacent driving lane travels in the opposite direction",
                    ego_waypoint,
                    candidate,
                    side,
                )
                continue

            try:
                route_signature = validate_adjacent_lane_route(
                    ego_waypoint,
                    candidate,
                    maximum_initial_distance_m + maximum_route_length_m,
                )
                npc_waypoint = waypoint_ahead(
                    candidate,
                    maximum_initial_distance_m,
                    ego_waypoint,
                )
                ego_ahead = waypoint_ahead(
                    ego_waypoint,
                    maximum_initial_distance_m,
                    ego_waypoint,
                )
                if _adjacent_lane_side(ego_ahead, npc_waypoint) != side:
                    raise RuntimeError(
                        "Ego and NPC routes are no longer adjacent at the "
                        "maximum initial gap"
                    )
            except (RuntimeError, ValueError, AttributeError, TypeError) as error:
                reject(
                    "route_infeasible",
                    error,
                    ego_waypoint,
                    candidate,
                    side,
                )
                continue

            try:
                ego_transform = transform_from_waypoint(carla, ego_waypoint)
                npc_transform = transform_from_waypoint(carla, npc_waypoint)
                validate_spawn_transform(ego_transform)
                validate_spawn_transform(npc_transform)
                validate_spawn_ahead(
                    ego_transform,
                    npc_transform,
                )
                validate_spawn_separation(ego_transform, npc_transform)
            except (RuntimeError, ValueError, AttributeError, TypeError) as error:
                reject(
                    "invalid_spawn_transform_or_separation",
                    error,
                    ego_waypoint,
                    candidate,
                    side,
                )
                continue

            validation_signature = tuple(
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
            )
            pair_inputs = {
                "ego": _topology_record(ego_waypoint),
                "npc_lane": _topology_record(candidate),
                "npc_lane_side": side,
                "maximum_gap_waypoint": _topology_record(npc_waypoint),
                "validation_signature": validation_signature,
                "route_signature": route_signature,
            }
            pair_id = "spawn-" + hashlib.sha256(
                json.dumps(pair_inputs, sort_keys=True).encode("utf-8")
            ).hexdigest()[:16]
            if pair_id in seen_pair_ids:
                continue
            seen_pair_ids.add(pair_id)
            pairs.append(
                SpawnPairCandidate(
                    pair_id=pair_id,
                    ego_waypoint=ego_waypoint,
                    npc_lane_waypoint=candidate,
                    npc_lane_side=side,
                    ego_transform=ego_transform,
                    validation_signature=validation_signature,
                    route_signature=route_signature,
                )
            )

    diagnostics = {
        "waypoints_examined": len(waypoints),
        "driving_waypoints_examined": sum(
            1
            for waypoint in waypoints
            if is_driving_waypoint(waypoint) and not _is_junction(waypoint)
        ),
        "candidate_lane_sides_examined": examined_lane_sides,
        "valid_pair_count": len(pairs),
        "rejected_by_category": dict(sorted(rejections.items())),
        "rejection_samples_by_category": dict(sorted(rejection_samples.items())),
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
    pairs.sort(key=lambda pair: pair.pair_id)
    normalized_pairs = [
        {
            "pair_id": pair.pair_id,
            "side": pair.npc_lane_side,
            "signature": _json_compatible(pair.validation_signature),
            "route_signature": _json_compatible(pair.route_signature),
        }
        for pair in pairs
    ]
    pool_inputs = {
        "map_name": normalized_map_name,
        "maximum_initial_distance_m": float(maximum_initial_distance_m),
        "maximum_route_length_m": float(maximum_route_length_m),
        "validated_corridor_length_m": (
            float(maximum_initial_distance_m) + float(maximum_route_length_m)
        ),
        "waypoint_spacing_m": float(waypoint_spacing_m),
        "route_validation_step_m": 2.0,
        "pairs": normalized_pairs,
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
        waypoint_spacing_m=float(waypoint_spacing_m),
        diagnostics=diagnostics,
        fingerprint=pool_inputs,
    )


def resolve_spawn_pair(
    pair: SpawnPairCandidate,
    scenario: Any,
    carla: Any,
    route_lookahead_m: float,
) -> Tuple[Any, Any, Any]:
    """Resolve and revalidate the scenario-specific NPC transform from a pool pair."""
    diagnostics = {
        "pair_id": pair.pair_id,
        "npc_lane_side_from_ego": pair.npc_lane_side,
        "validation_stage": "scenario_parameters",
        "scenario_parameters": {
            "ego_speed_kmh": getattr(scenario, "ego_speed_kmh", None),
            "npc_speed_kmh": getattr(scenario, "npc_speed_kmh", None),
            "initial_distance_m": getattr(scenario, "initial_distance_m", None),
            "cut_in_time_s": getattr(scenario, "cut_in_time_s", None),
        },
    }
    try:
        initial_distance_m = float(scenario.initial_distance_m)
        if not math.isfinite(initial_distance_m) or initial_distance_m <= 0:
            raise ValueError("Initial distance must be finite and positive")
        route_lookahead_m = float(route_lookahead_m)
        if not math.isfinite(route_lookahead_m) or route_lookahead_m <= 0:
            raise ValueError("Route lookahead must be finite and positive")
        ego_speed_mps = float(scenario.ego_speed_kmh) / 3.6
        npc_speed_mps = float(scenario.npc_speed_kmh) / 3.6
        cut_in_time_s = float(scenario.cut_in_time_s)
        if (
            not math.isfinite(ego_speed_mps)
            or not math.isfinite(npc_speed_mps)
            or not math.isfinite(cut_in_time_s)
            or ego_speed_mps <= 0
            or npc_speed_mps <= 0
            or cut_in_time_s <= 0
        ):
            raise ValueError("Scenario speeds and cut-in time must be finite and positive")
        gap_at_cut_in_m = predicted_cut_in_gap_m(
            initial_distance_m,
            float(scenario.ego_speed_kmh),
            float(scenario.npc_speed_kmh),
            cut_in_time_s,
        )
        diagnostics["route_lookahead_m"] = round(route_lookahead_m, 3)
        diagnostics["npc_cut_in_route_distance_m"] = round(
            initial_distance_m + npc_speed_mps * cut_in_time_s,
            3,
        )
        diagnostics["estimated_gap_at_cut_in_m"] = round(
            gap_at_cut_in_m,
            3,
        )
        if gap_at_cut_in_m <= MIN_CUT_IN_GAP_M:
            raise RuntimeError(
                "NPC is not predicted to remain ahead of ego at cut-in time "
                "({:.2f} m)".format(gap_at_cut_in_m)
            )
        diagnostics["validation_stage"] = "adjacent_route"
        validate_adjacent_lane_route(
            pair.ego_waypoint,
            pair.npc_lane_waypoint,
            initial_distance_m + route_lookahead_m,
        )
        diagnostics["validation_stage"] = "spawn_gap"
        npc_waypoint = waypoint_ahead(
            pair.npc_lane_waypoint,
            initial_distance_m,
            pair.ego_waypoint,
        )
        ego_ahead = waypoint_ahead(
            pair.ego_waypoint,
            initial_distance_m,
            pair.ego_waypoint,
        )
        if _adjacent_lane_side(ego_ahead, npc_waypoint) != pair.npc_lane_side:
            raise RuntimeError(
                "Ego and NPC routes are not adjacent at the configured gap"
            )
        diagnostics["validation_stage"] = "cut_in_position"
        npc_cut_in_distance_m = (
            initial_distance_m + npc_speed_mps * cut_in_time_s
        )
        npc_at_cut_in = waypoint_ahead(
            pair.npc_lane_waypoint,
            npc_cut_in_distance_m,
            pair.ego_waypoint,
        )
        ego_lane_at_npc_position = waypoint_ahead(
            pair.ego_waypoint,
            npc_cut_in_distance_m,
            pair.ego_waypoint,
        )
        ego_at_cut_in = waypoint_ahead(
            pair.ego_waypoint,
            ego_speed_mps * cut_in_time_s,
            pair.ego_waypoint,
        )
        if (
            _adjacent_lane_side(ego_lane_at_npc_position, npc_at_cut_in)
            != pair.npc_lane_side
        ):
            raise RuntimeError(
                "Ego and NPC lanes are not adjacent at the scenario cut-in "
                "position"
            )
        ego_lane_after_gap = waypoint_ahead(
            ego_at_cut_in,
            gap_at_cut_in_m,
            ego_at_cut_in,
        )
        if (
            _adjacent_lane_side(ego_lane_after_gap, npc_at_cut_in)
            != pair.npc_lane_side
        ):
            raise RuntimeError(
                "Predicted cut-in gap does not resolve to the adjacent ego lane"
            )
        diagnostics["validation_stage"] = "spawn_transform"
        npc_transform = transform_from_waypoint(carla, npc_waypoint)
        validate_spawn_transform(pair.ego_transform)
        validate_spawn_transform(npc_transform)
        validate_spawn_ahead(pair.ego_transform, npc_transform)
        validate_spawn_separation(pair.ego_transform, npc_transform)
        diagnostics["validation_stage"] = "complete"
    except (RuntimeError, ValueError, AttributeError, TypeError) as error:
        raise SpawnPairValidationError(
            "scenario_spawn_pair_infeasible",
            str(error),
            diagnostics,
        ) from error
    return pair.ego_waypoint, npc_waypoint, npc_transform
