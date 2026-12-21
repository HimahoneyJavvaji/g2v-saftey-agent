"""Actual CARLA cut-in execution. No simulator fallback is provided."""
from __future__ import annotations

import logging
import math
import time
from typing import Any, Dict, List, Optional, Tuple

from src.scenario.schema import CutInScenario
from src.verification.distance import (
    bounding_box_geometry_from_vertices,
    euclidean_distance,
)
from src.verification.ttc import (
    longitudinal_closing_speed,
    projected_time_to_collision,
    cut_in_conflict_prediction,
)

from .connection import connect, import_carla
from .cut_in import (
    apply_lane_following_control,
    apply_npc_control,
    cut_in_path_entry_status,
    kmh_to_mps,
    transition_maneuver_status,
)
from .vehicles import (
    adjacent_driving_lane,
    lane_offset,
    spawn_vehicle,
    transform_from_waypoint,
    validate_spawn_ahead,
    validate_adjacent_lane_route,
    validate_spawn_separation,
    waypoint_ahead,
)
from .world import (
    WorldSettingsGuard,
    map_names_match,
    wait_for_world_ready,
)

LOGGER = logging.getLogger(__name__)


def _finite_number(value: Any) -> Optional[float]:
    number = float(value)
    return number if math.isfinite(number) else None


def _optional_finite_number(value: Any) -> Optional[float]:
    if value is None:
        return None
    try:
        number = float(value)
    except (OverflowError, TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _collision_event_record(event: Any, start_timestamp_s: float) -> Dict[str, Any]:
    raw_timestamp = _optional_finite_number(getattr(event, "timestamp", None))
    other_actor = getattr(event, "other_actor", None)
    actor_id = getattr(other_actor, "id", None)
    actor_type = getattr(other_actor, "type_id", None)
    impulse = getattr(event, "normal_impulse", None)
    return {
        "timestamp_raw_s": raw_timestamp,
        "timestamp_run_relative_s": (
            _optional_finite_number(raw_timestamp - start_timestamp_s)
            if raw_timestamp is not None
            else None
        ),
        "other_actor_id": actor_id,
        "other_actor_type_id": actor_type,
        "normal_impulse_world_n_s": (
            _vector3_record(impulse) if impulse is not None else None
        ),
    }


def _vector3_record(vector: Any) -> Dict[str, Any]:
    return {
        "x": _finite_number(vector.x),
        "y": _finite_number(vector.y),
        "z": _finite_number(vector.z),
    }


def _rotation_record(rotation: Any) -> Dict[str, Any]:
    return {
        "pitch_deg": _finite_number(rotation.pitch),
        "yaw_deg": _finite_number(rotation.yaw),
        "roll_deg": _finite_number(rotation.roll),
    }


def _waypoint_identity(waypoint: Any) -> Tuple[int, int, int]:
    return (
        int(waypoint.road_id),
        int(waypoint.section_id),
        int(waypoint.lane_id),
    )


def _waypoint_record(waypoint: Any) -> Dict[str, Any]:
    return {
        "road_id": int(waypoint.road_id),
        "section_id": int(waypoint.section_id),
        "lane_id": int(waypoint.lane_id),
        "s_m": _finite_number(waypoint.s),
        "lane_width_m": _finite_number(waypoint.lane_width),
        "lane_type": str(waypoint.lane_type),
        "is_junction": bool(waypoint.is_junction),
        "transform": {
            "location_world_m": _vector3_record(waypoint.transform.location),
            "rotation_world_deg": _rotation_record(waypoint.transform.rotation),
        },
    }


def _lane_transition_evidence(
    previous_npc_lane: Any,
    current_npc_lane: Tuple[int, int, int],
    current_ego_lane: Tuple[int, int, int],
    target_npc_lane: Tuple[int, int, int],
    timestamp_s: float,
) -> List[Dict[str, Any]]:
    if previous_npc_lane is None or previous_npc_lane == current_npc_lane:
        return []

    events = [
        {
            "event_type": "lane_identity_changed",
            "timestamp_s": timestamp_s,
            "from": {
                "road_id": previous_npc_lane[0],
                "section_id": previous_npc_lane[1],
                "lane_id": previous_npc_lane[2],
            },
            "to": {
                "road_id": current_npc_lane[0],
                "section_id": current_npc_lane[1],
                "lane_id": current_npc_lane[2],
            },
            "matches_target_lane_identity": current_npc_lane == target_npc_lane,
            "matches_ego_lane_identity": current_npc_lane == current_ego_lane,
        }
    ]
    if current_npc_lane == current_ego_lane:
        events.append(
            {
                "event_type": "entered_ego_lane_identity",
                "timestamp_s": timestamp_s,
                "from": {
                    "road_id": previous_npc_lane[0],
                    "section_id": previous_npc_lane[1],
                    "lane_id": previous_npc_lane[2],
                },
                "to": {
                    "road_id": current_npc_lane[0],
                    "section_id": current_npc_lane[1],
                    "lane_id": current_npc_lane[2],
                },
            }
        )
    return events


def _bounding_box_world_vertices(
    bounding_box: Any,
    vehicle_transform: Any,
) -> List[Any]:
    """Get CARLA 0.9.15 bounding-box corners in world coordinates."""
    return list(bounding_box.get_world_vertices(vehicle_transform))


def _bounding_box_record(
    bounding_box: Any,
    vehicle_transform: Any,
) -> Tuple[Dict[str, Any], List[Any]]:
    extent = bounding_box.extent
    local_center = bounding_box.location
    local_rotation = bounding_box.rotation
    vertices = _bounding_box_world_vertices(bounding_box, vehicle_transform)
    vertex_records = [
        {"x": _finite_number(vertex.x), "y": _finite_number(vertex.y)}
        for vertex in vertices
    ]
    vertices_measured = bool(vertex_records) and all(
        vertex["x"] is not None and vertex["y"] is not None
        for vertex in vertex_records
    )
    extent_x = _finite_number(extent.x)
    extent_y = _finite_number(extent.y)
    extent_z = _finite_number(extent.z)
    return (
        {
            "dimensions_m": {
                "length_x": 2.0 * abs(extent_x) if extent_x is not None else None,
                "width_y": 2.0 * abs(extent_y) if extent_y is not None else None,
                "height_z": 2.0 * abs(extent_z) if extent_z is not None else None,
            },
            "extent_m": {
                "x": extent_x,
                "y": extent_y,
                "z": extent_z,
            },
            "local_center_offset_m": _vector3_record(local_center),
            "local_rotation_deg": _rotation_record(local_rotation),
            "world_vertices_xy": vertex_records,
            "world_vertices_status": (
                "measured" if vertices_measured else "insufficient_evidence"
            ),
        },
        vertices,
    )


def _bounding_box_dimensions_m(bounding_box: Any) -> Tuple[float, float]:
    """Return CARLA bounding-box length and width along its local x/y axes."""
    return (
        2.0 * abs(float(bounding_box.extent.x)),
        2.0 * abs(float(bounding_box.extent.y)),
    )


def _cut_in_prediction_with_bounding_boxes(
    relative_position: Any,
    relative_velocity: Any,
    forward: Any,
    right: Any,
    ego_heading_rad: float,
    npc_heading_rad: float,
    ego_bounding_box: Any,
    npc_bounding_box: Any,
    time_horizon_s: float,
) -> Any:
    ego_length_m, ego_width_m = _bounding_box_dimensions_m(ego_bounding_box)
    npc_length_m, npc_width_m = _bounding_box_dimensions_m(npc_bounding_box)
    return cut_in_conflict_prediction(
        relative_position,
        relative_velocity,
        forward,
        right,
        ego_heading_rad,
        npc_heading_rad,
        ego_length_m,
        ego_width_m,
        npc_length_m,
        npc_width_m,
        time_horizon_s,
    )


def _relative_velocity_ego_axes(
    relative_velocity: Tuple[float, float],
    forward: Any,
    right: Any,
) -> Dict[str, Any]:
    forward_length = math.hypot(float(forward.x), float(forward.y))
    right_length = math.hypot(float(right.x), float(right.y))
    if forward_length <= 1e-12 or right_length <= 1e-12:
        return {
            "forward_mps": None,
            "right_mps": None,
            "status": "invalid_ego_axes",
        }
    forward_mps = (
            relative_velocity[0] * float(forward.x) / forward_length
            + relative_velocity[1] * float(forward.y) / forward_length
    )
    right_mps = (
            relative_velocity[0] * float(right.x) / right_length
            + relative_velocity[1] * float(right.y) / right_length
    )
    if not math.isfinite(forward_mps) or not math.isfinite(right_mps):
        return {
            "forward_mps": None,
            "right_mps": None,
            "status": "invalid_measurement",
        }
    return {
        "forward_mps": forward_mps,
        "right_mps": right_mps,
        "status": "measured",
    }


class CarlaSimulator:
    def __init__(self, config: Dict[str, Any]) -> None:
        self.config = config

    def run(self, scenario: CutInScenario, seed: int) -> Dict[str, Any]:
        client = connect(self.config)
        carla = import_carla()

        requested_town = self.config["carla"]["town"]
        current_world = client.get_world()

        if map_names_match(
            current_world.get_map().name,
            requested_town,
        ):
            world = current_world
        else:
            world = client.load_world(requested_town)

        world.set_weather(carla.WeatherParameters.ClearNoon)

        wait_for_world_ready(world)

        actors: List[Any] = []
        collision_events: List[Any] = []
        started = time.perf_counter()

        try:
            with WorldSettingsGuard(
                world,
                self.config["carla"]["fixed_delta_seconds"],
            ):
                world_map = world.get_map()
                spawn_points = world_map.get_spawn_points()

                if len(spawn_points) < 2:
                    raise RuntimeError(
                        "CARLA map does not provide two spawn points"
                    )

                ego_waypoint = None
                npc_waypoint = None
                ego_transform = None
                npc_transform = None

                diagnostics = {
                    "ego_lane_validation": 0,
                    "npc_lane": 0,
                    "ahead_waypoint": 0,
                    "compatible_route_lookahead": 0,
                    "transform": 0,
                    "spawn_direction_or_order": 0,
                    "spawn_separation": 0,
                }
                last_route_rejection = None
                route_lookahead_m = (
                    max(
                        kmh_to_mps(scenario.ego_speed_kmh),
                        kmh_to_mps(scenario.npc_speed_kmh),
                    )
                    * float(scenario.cut_in_time_s)
                    + float(scenario.initial_distance_m)
                )

                # ---------------------------------------------------------
                # Find a same-direction two-lane placement with NPC ahead.
                # ---------------------------------------------------------
                for spawn_point in spawn_points:

                    # -----------------------------------------------------
                    # 1. Resolve ego waypoint.
                    # -----------------------------------------------------
                    try:
                        base_waypoint = world_map.get_waypoint(
                            spawn_point.location,
                            project_to_road=True,
                        )

                        candidate_ego = lane_offset(
                            base_waypoint,
                            scenario.ego_lane - 1,
                            base_waypoint,
                        )

                    except RuntimeError:
                        diagnostics["ego_lane_validation"] += 1
                        continue

                    # -----------------------------------------------------
                    # 2. Resolve the adjacent NPC lane from the ego lane.
                    #
                    # npc_lane=2 and ego_lane=1 means:
                    # NPC should occupy the next adjacent driving lane.
                    # -----------------------------------------------------
                    try:
                        if scenario.npc_lane - scenario.ego_lane != 1:
                            raise RuntimeError(
                                "Only the next adjacent NPC lane is supported"
                            )

                        candidate_npc_base = adjacent_driving_lane(
                            candidate_ego,
                            candidate_ego,
                        )

                    except RuntimeError:
                        diagnostics["npc_lane"] += 1
                        continue

                    # -----------------------------------------------------
                    # 3. Place the NPC ahead on the selected same-direction lane.
                    # -----------------------------------------------------
                    try:
                        candidate_npc = waypoint_ahead(
                            candidate_npc_base,
                            scenario.initial_distance_m,
                            candidate_ego,
                        )
                    except RuntimeError:
                        diagnostics["ahead_waypoint"] += 1
                        continue

                    # -----------------------------------------------------
                    # 4. Require the paired lanes to remain connected well
                    # beyond the configured cut-in trigger.
                    # -----------------------------------------------------
                    try:
                        validate_adjacent_lane_route(
                            candidate_ego,
                            candidate_npc,
                            route_lookahead_m,
                        )
                    except RuntimeError as error:
                        diagnostics["compatible_route_lookahead"] += 1
                        last_route_rejection = str(error)
                        continue

                    # -----------------------------------------------------
                    # 5. Convert waypoints into vehicle transforms.
                    # -----------------------------------------------------
                    try:
                        candidate_ego_transform = transform_from_waypoint(
                            carla,
                            candidate_ego,
                        )

                        candidate_npc_transform = transform_from_waypoint(
                            carla,
                            candidate_npc,
                        )

                    except RuntimeError:
                        diagnostics["transform"] += 1
                        continue

                    try:
                        validate_spawn_ahead(
                            candidate_ego_transform,
                            candidate_npc_transform,
                        )
                    except RuntimeError:
                        diagnostics["spawn_direction_or_order"] += 1
                        continue

                    # -----------------------------------------------------
                    # 6. Make sure the vehicles do not spawn too close.
                    # -----------------------------------------------------
                    try:
                        validate_spawn_separation(
                            candidate_ego_transform,
                            candidate_npc_transform,
                        )

                    except RuntimeError:
                        diagnostics["spawn_separation"] += 1
                        continue

                    # -----------------------------------------------------
                    # Valid placement found.
                    # -----------------------------------------------------
                    ego_waypoint = candidate_ego
                    npc_waypoint = candidate_npc
                    ego_transform = candidate_ego_transform
                    npc_transform = candidate_npc_transform

                    break

                # ---------------------------------------------------------
                # No valid placement found.
                # ---------------------------------------------------------
                if (
                    ego_waypoint is None
                    or npc_waypoint is None
                    or ego_transform is None
                    or npc_transform is None
                ):
                    print("Spawn candidate diagnostics:")

                    for stage, count in diagnostics.items():
                        print(f"{stage}: {count}")

                    print(
                        f"total_spawn_points_examined: "
                        f"{len(spawn_points)}"
                    )
                    if last_route_rejection is not None:
                        print(
                            "last_route_rejection: "
                            f"{last_route_rejection}"
                        )

                    raise RuntimeError(
                        "Could not find a spawn pair on adjacent, "
                        "same-direction driving lanes with compatible "
                        "non-junction routes for "
                        f"{route_lookahead_m:.1f} m on map "
                        f"{self.config['carla']['town']}"
                    )

                # ---------------------------------------------------------
                # Spawn ego vehicle.
                # ---------------------------------------------------------
                ego = spawn_vehicle(
                    world,
                    self.config["carla"]["ego_blueprint"],
                    ego_transform,
                )

                # ---------------------------------------------------------
                # Spawn NPC vehicle.
                # ---------------------------------------------------------
                npc = spawn_vehicle(
                    world,
                    self.config["carla"]["npc_blueprint"],
                    npc_transform,
                )

                actors.extend([ego, npc])

                # ---------------------------------------------------------
                # Collision sensor.
                # ---------------------------------------------------------
                collision_bp = world.get_blueprint_library().find(
                    "sensor.other.collision"
                )

                sensor = world.spawn_actor(
                    collision_bp,
                    carla.Transform(),
                    attach_to=ego,
                )

                if sensor is None:
                    raise RuntimeError(
                        "Could not spawn collision sensor"
                    )

                actors.append(sensor)
                sensor.listen(collision_events.append)

                # ---------------------------------------------------------
                # Simulation loop.
                # ---------------------------------------------------------
                samples: List[Dict[str, Any]] = []

                start_timestamp = (
                    world.get_snapshot()
                    .timestamp
                    .elapsed_seconds
                )
                npc_transition_start_s = None
                npc_transition_reached_s = None
                npc_maneuver_start_s = None
                npc_cut_in_completed = False
                npc_maneuver_status = "not_started"
                npc_maneuver_failure_reason = None
                npc_target_lane_id = ego_waypoint.lane_id
                npc_target_lane_key = _waypoint_identity(ego_waypoint)
                npc_target_lane_record = _waypoint_record(ego_waypoint)
                previous_npc_lane_key = None

                ticks = math.ceil(
                    scenario.simulation_duration_s
                    / self.config["carla"]["fixed_delta_seconds"]
                )

                for _ in range(ticks):
                    world.tick()

                    snapshot = world.get_snapshot()

                    elapsed = (
                        snapshot.timestamp.elapsed_seconds
                        - start_timestamp
                    )

                    # -----------------------------------------------------
                    # NPC cut-in control.
                    # -----------------------------------------------------
                    ego_waypoint_for_control = world_map.get_waypoint(
                        ego.get_location(),
                        project_to_road=True,
                    )
                    npc_target_lane_key = _waypoint_identity(
                        ego_waypoint_for_control
                    )
                    npc_target_lane_id = ego_waypoint_for_control.lane_id
                    npc_target_lane_record = _waypoint_record(
                        ego_waypoint_for_control
                    )
                    control_maneuver_status, control_failure_reason = apply_npc_control(
                        npc,
                        world_map,
                        kmh_to_mps(scenario.npc_speed_kmh),
                        elapsed,
                        scenario.cut_in_time_s,
                        ego_waypoint_for_control,
                        npc_maneuver_status,
                    )
                    if npc_maneuver_status not in {"completed", "failed"}:
                        if control_maneuver_status == "failed":
                            npc_maneuver_status = transition_maneuver_status(
                                npc_maneuver_status,
                                "fail",
                            )
                            npc_maneuver_failure_reason = control_failure_reason
                        elif control_maneuver_status == "in_progress":
                            if npc_maneuver_status == "not_started":
                                npc_maneuver_start_s = elapsed
                            npc_maneuver_status = transition_maneuver_status(
                                npc_maneuver_status,
                                "trigger",
                            )
                    apply_lane_following_control(
                        ego,
                        world_map,
                        kmh_to_mps(scenario.ego_speed_kmh),
                    )

                    # -----------------------------------------------------
                    # Current vehicle positions.
                    # -----------------------------------------------------
                    ego_location = ego.get_location()
                    npc_location = npc.get_location()

                    distance = euclidean_distance(
                        (
                            ego_location.x,
                            ego_location.y,
                        ),
                        (
                            npc_location.x,
                            npc_location.y,
                        ),
                    )

                    # -----------------------------------------------------
                    # Current vehicle velocities.
                    # -----------------------------------------------------
                    ego_velocity = ego.get_velocity()
                    npc_velocity = npc.get_velocity()

                    ego_transform = ego.get_transform()
                    npc_transform = npc.get_transform()
                    ego_heading_rad = math.radians(ego_transform.rotation.yaw)
                    npc_heading_rad = math.radians(npc_transform.rotation.yaw)
                    ego_bounding_box = ego.bounding_box
                    npc_bounding_box = npc.bounding_box
                    ego_bounding_box_record, ego_box_vertices = _bounding_box_record(
                        ego_bounding_box,
                        ego_transform,
                    )
                    npc_bounding_box_record, npc_box_vertices = _bounding_box_record(
                        npc_bounding_box,
                        npc_transform,
                    )
                    bounding_box_geometry = bounding_box_geometry_from_vertices(
                        ego_box_vertices,
                        npc_box_vertices,
                    )
                    bounding_box_clearance_m = bounding_box_geometry.projection_gap_m
                    bounding_box_clearance_status = bounding_box_geometry.projection_status

                    # -----------------------------------------------------
                    # Current ego lane and forward direction.
                    # -----------------------------------------------------
                    ego_waypoint_now = world_map.get_waypoint(
                        ego_location,
                        project_to_road=True,
                    )
                    npc_waypoint_now = world_map.get_waypoint(
                        npc_location,
                        project_to_road=True,
                    )
                    ego_lane_id = ego_waypoint_now.lane_id
                    npc_lane_id = npc_waypoint_now.lane_id
                    ego_waypoint_record = _waypoint_record(ego_waypoint_now)
                    npc_waypoint_record = _waypoint_record(npc_waypoint_now)
                    ego_lane_key = _waypoint_identity(ego_waypoint_now)
                    npc_lane_key = _waypoint_identity(npc_waypoint_now)
                    prior_npc_lane_key = previous_npc_lane_key
                    npc_lane_transition_events = _lane_transition_evidence(
                        prior_npc_lane_key,
                        npc_lane_key,
                        ego_lane_key,
                        npc_target_lane_key,
                        elapsed,
                    )
                    npc_entered_ego_lane_this_tick = any(
                        event["event_type"] == "entered_ego_lane_identity"
                        for event in npc_lane_transition_events
                    )
                    npc_shares_ego_lane_identity = npc_lane_key == ego_lane_key
                    npc_target_lane_key = _waypoint_identity(ego_waypoint_now)
                    npc_target_lane_id = ego_waypoint_now.lane_id
                    npc_target_lane_record = _waypoint_record(ego_waypoint_now)
                    npc_matches_target_lane_identity = (
                        npc_lane_key == npc_target_lane_key
                    )
                    if (
                        npc_transition_start_s is None
                        and npc_maneuver_status == "in_progress"
                        and prior_npc_lane_key is not None
                        and prior_npc_lane_key[:2] == npc_lane_key[:2]
                        and prior_npc_lane_key[2] != npc_lane_key[2]
                        and npc_lane_key[:2] == npc_target_lane_key[:2]
                    ):
                        npc_transition_start_s = elapsed
                    previous_npc_lane_key = npc_lane_key

                    forward = (
                        ego_waypoint_now
                        .transform
                        .get_forward_vector()
                    )

                    # -----------------------------------------------------
                    # Relative position and velocity.
                    # -----------------------------------------------------
                    relative_position = (
                        npc_location.x - ego_location.x,
                        npc_location.y - ego_location.y,
                    )

                    relative_velocity = (
                        npc_velocity.x - ego_velocity.x,
                        npc_velocity.y - ego_velocity.y,
                    )

                    right = ego_waypoint_now.transform.get_right_vector()
                    relative_velocity_ego_axes = _relative_velocity_ego_axes(
                        relative_velocity,
                        forward,
                        right,
                    )
                    closing_speed = longitudinal_closing_speed(
                        relative_position,
                        relative_velocity,
                        (forward.x, forward.y),
                    )
                    ttc_s = projected_time_to_collision(
                        relative_position,
                        relative_velocity,
                        (forward.x, forward.y),
                        (right.x, right.y),
                        float(self.config["safety"].get("ttc_lateral_corridor_m", 2.5)),
                    )
                    cut_in_prediction = _cut_in_prediction_with_bounding_boxes(
                        relative_position,
                        relative_velocity,
                        (forward.x, forward.y),
                        (right.x, right.y),
                        ego_heading_rad,
                        npc_heading_rad,
                        ego_bounding_box,
                        npc_bounding_box,
                        scenario.simulation_duration_s,
                    )
                    relative_longitudinal_m = cut_in_prediction.relative_longitudinal_m
                    relative_lateral_m = cut_in_prediction.relative_lateral_m
                    cut_in_path_status = cut_in_path_entry_status(
                        npc_waypoint_now,
                        ego_waypoint_now,
                        ego_waypoint_now,
                        npc_transition_start_s is not None,
                        relative_longitudinal_m,
                        float(scenario.initial_distance_m),
                        relative_lateral_m,
                        float(ego_waypoint_now.lane_width),
                    )
                    if npc_maneuver_status == "failed":
                        cut_in_path_status = "maneuver_failed"
                    entered_ego_path_this_tick = (
                        npc_maneuver_status == "in_progress"
                        and not npc_cut_in_completed
                        and cut_in_path_status == "entered_ego_path"
                    )
                    if entered_ego_path_this_tick:
                        npc_cut_in_completed = True
                        npc_maneuver_status = transition_maneuver_status(
                            npc_maneuver_status,
                            "complete",
                        )
                        npc_transition_reached_s = elapsed
                        npc_lane_transition_events.append(
                            {
                                "event_type": "entered_ego_path",
                                "timestamp_s": elapsed,
                                "from": (
                                    {
                                        "road_id": prior_npc_lane_key[0],
                                        "section_id": prior_npc_lane_key[1],
                                        "lane_id": prior_npc_lane_key[2],
                                    }
                                    if prior_npc_lane_key is not None
                                    else None
                                ),
                                "to": {
                                    "road_id": npc_lane_key[0],
                                    "section_id": npc_lane_key[1],
                                    "lane_id": npc_lane_key[2],
                                },
                                "relative_longitudinal_m": _finite_number(
                                    relative_longitudinal_m
                                ),
                                "maximum_gap_m": _finite_number(
                                    scenario.initial_distance_m
                                ),
                            }
                        )

                    if npc_maneuver_status == "completed":
                        npc_lane_transition_status = "reached_target"
                        cut_in_path_status = "completed"
                    elif npc_maneuver_status == "in_progress":
                        npc_lane_transition_status = "in_progress"
                    elif npc_maneuver_status == "failed":
                        npc_lane_transition_status = "failed"
                    else:
                        npc_lane_transition_status = "not_started"

                    # -----------------------------------------------------
                    # Lane deviation.
                    # -----------------------------------------------------
                    lane_center = (
                        ego_waypoint_now
                        .transform
                        .location
                    )

                    right = (
                        ego_waypoint_now
                        .transform
                        .get_right_vector()
                    )

                    offset_x = (
                        ego_location.x
                        - lane_center.x
                    )

                    offset_y = (
                        ego_location.y
                        - lane_center.y
                    )

                    lane_deviation = abs(
                        offset_x * right.x
                        + offset_y * right.y
                    )

                    # -----------------------------------------------------
                    # Store safety measurements.
                    # -----------------------------------------------------
                    samples.append(
                        {
                            "timestamp_s": elapsed,
                            "distance_m": distance,
                            "ttc_s": _finite_number(ttc_s),
                                "legacy_ttc_s": _finite_number(ttc_s),
                            "ttc_metric": "projected_longitudinal_ttc_s",
                                "cut_in_ttc_s": _finite_number(cut_in_prediction.ttc_s) if cut_in_prediction.ttc_s is not None else None,
                                "ttc_status": cut_in_prediction.status,
                                "ttc_reason": cut_in_prediction.reason,
                            "cut_in_ttc_status": cut_in_prediction.status,
                            "cut_in_ttc_reason": cut_in_prediction.reason,
                            "predicted_future_overlap": (
                                cut_in_prediction.ttc_s is not None
                                and cut_in_prediction.ttc_s > 0.0
                            ),
                            "predicted_overlap_at_t0": (
                                cut_in_prediction.ttc_s is not None
                                and cut_in_prediction.ttc_s <= 0.0
                            ),
                                "relative_longitudinal_m": _finite_number(
                                    relative_longitudinal_m
                                ),
                                "relative_lateral_m": _finite_number(
                                    relative_lateral_m
                                ),
                                "relative_position_world_m": {
                                    "x": _finite_number(relative_position[0]),
                                    "y": _finite_number(relative_position[1]),
                                    "z": _finite_number(npc_location.z - ego_location.z),
                                },
                                "relative_velocity_world_mps": {
                                    "x": _finite_number(relative_velocity[0]),
                                    "y": _finite_number(relative_velocity[1]),
                                    "z": _finite_number(npc_velocity.z - ego_velocity.z),
                                },
                                "relative_velocity_ego_axes_mps": relative_velocity_ego_axes,
                                "ttc_ego_forward_world_xy": {
                                    "x": _finite_number(forward.x),
                                    "y": _finite_number(forward.y),
                                },
                                "ttc_ego_right_world_xy": {
                                    "x": _finite_number(right.x),
                                    "y": _finite_number(right.y),
                                },
                                "ttc_prediction_time_horizon_s": float(
                                    scenario.simulation_duration_s
                                ),
                                "closing_speed_mps": _finite_number(closing_speed),
                                "lane_deviation_m": _finite_number(lane_deviation),
                                "ego_speed_kmh_actual": _finite_number(
                                    math.hypot(ego_velocity.x, ego_velocity.y) * 3.6
                                ),
                                "npc_speed_kmh_actual": _finite_number(
                                    math.hypot(npc_velocity.x, npc_velocity.y) * 3.6
                                ),
                                "ego_speed_target_kmh": _finite_number(
                                    scenario.ego_speed_kmh
                                ),
                                "npc_speed_target_kmh": _finite_number(
                                    scenario.npc_speed_kmh
                                ),
                                "ego_location_x": _finite_number(ego_location.x),
                                "ego_location_y": _finite_number(ego_location.y),
                                "ego_location_z": _finite_number(ego_location.z),
                                "npc_location_x": _finite_number(npc_location.x),
                                "npc_location_y": _finite_number(npc_location.y),
                                "npc_location_z": _finite_number(npc_location.z),
                                "ego_heading_rad": _finite_number(ego_heading_rad),
                                "npc_heading_rad": _finite_number(npc_heading_rad),
                                "ego_lane_id": ego_lane_id,
                                "npc_lane_id": npc_lane_id,
                                "npc_target_lane_id": npc_target_lane_id,
                                "ego_waypoint": ego_waypoint_record,
                                "npc_waypoint": npc_waypoint_record,
                                "npc_target_lane": npc_target_lane_record,
                                "npc_target_road_id": npc_target_lane_key[0],
                                "npc_target_section_id": npc_target_lane_key[1],
                                "npc_same_numeric_lane_id_as_ego": (
                                    npc_lane_id == ego_lane_id
                                ),
                                "npc_shares_ego_lane_identity": (
                                    npc_shares_ego_lane_identity
                                ),
                                "npc_matches_target_lane_identity": (
                                    npc_matches_target_lane_identity
                                ),
                                "npc_entered_ego_lane_identity_this_tick": (
                                    npc_entered_ego_lane_this_tick
                                ),
                                "npc_ego_lane_entry_status": (
                                    "entered_this_tick"
                                    if npc_entered_ego_lane_this_tick
                                    else "shares_lane_identity"
                                    if npc_shares_ego_lane_identity
                                    else "not_same_lane_identity"
                                ),
                                "npc_lane_transition_events": (
                                    npc_lane_transition_events
                                ),
                                "npc_lane_transition_status": npc_lane_transition_status,
                                "npc_maneuver_status": npc_maneuver_status,
                                "npc_maneuver_failure_reason": npc_maneuver_failure_reason,
                                "npc_lane_transition_completion_basis": (
                                    "full_waypoint_identity_and_verified_path_entry"
                                ),
                                "npc_lane_transition_start_s": npc_transition_start_s,
                                "npc_lane_transition_reached_s": npc_transition_reached_s,
                                "npc_cut_in_completed": npc_cut_in_completed,
                                "npc_maneuver_start_s": npc_maneuver_start_s,
                                "npc_cut_in_status": cut_in_path_status,
                                "npc_cut_in_completion_basis": (
                                    "full_road_section_lane_identity_and_positive_"
                                    "longitudinal_gap_within_initial_distance"
                                ),
                                "npc_cut_in_maximum_gap_m": _finite_number(
                                    scenario.initial_distance_m
                                ),
                                "ego_speed_actual_kmh": _finite_number(
                                    math.hypot(ego_velocity.x, ego_velocity.y) * 3.6
                                ),
                                "npc_speed_actual_kmh": _finite_number(
                                    math.hypot(npc_velocity.x, npc_velocity.y) * 3.6
                                ),
                                "ego_velocity_world_mps": _vector3_record(
                                    ego_velocity
                                ),
                                "npc_velocity_world_mps": _vector3_record(
                                    npc_velocity
                                ),
                                "ego_bounding_box": ego_bounding_box_record,
                                "npc_bounding_box": npc_bounding_box_record,
                                "bounding_box_clearance_m": (
                                    _finite_number(bounding_box_clearance_m)
                                    if bounding_box_clearance_m is not None
                                    else None
                                ),
                                "bounding_box_clearance_status": bounding_box_clearance_status,
                                "bounding_box_clearance_method": (
                                    "minimum_separating_axis_projection_gap_xy"
                                ),
                                "bounding_box_euclidean_closest_boundary_distance_m": (
                                    _finite_number(
                                        bounding_box_geometry.euclidean_boundary_distance_m
                                    )
                                    if bounding_box_geometry.euclidean_boundary_distance_m is not None
                                    else None
                                ),
                                "bounding_box_euclidean_status": (
                                    "measured"
                                    if bounding_box_geometry.euclidean_boundary_distance_m is not None
                                    else "insufficient_evidence"
                                ),
                                "bounding_box_euclidean_method": (
                                    "minimum_xy_polygon_boundary_segment_distance"
                                ),
                                "bounding_box_relation": bounding_box_geometry.relation,
                                "bounding_box_overlap": bounding_box_geometry.overlap,
                                "current_bounding_box_overlap": (
                                    bounding_box_geometry.overlap
                                ),
                            }
                        )

                # ---------------------------------------------------------
                # Return raw simulation result.
                # ---------------------------------------------------------
                collision_event_records = [
                    _collision_event_record(event, start_timestamp)
                    for event in collision_events
                ]
                collision_event_records.sort(
                    key=lambda event: (
                        event["timestamp_raw_s"]
                        if event["timestamp_raw_s"] is not None
                        else float("inf")
                    )
                )
                first_collision_event = (
                    collision_event_records[0]
                    if collision_event_records
                    else None
                )
                return {
                    "scenario_id": scenario.scenario_id,
                    "simulation_duration_s": (
                        scenario.simulation_duration_s
                    ),
                    "samples": samples,
                    "collision": bool(collision_events),
                    "completed": True,
                    "simulation_start_timestamp_s": start_timestamp,
                    "wall_clock_time_s": (
                        time.perf_counter() - started
                    ),
                    "collision_timestamp_s": (
                        first_collision_event["timestamp_run_relative_s"]
                        if first_collision_event is not None
                        else None
                    ),
                    "collision_timestamp_raw_s": (
                        first_collision_event["timestamp_raw_s"]
                        if first_collision_event is not None
                        else None
                    ),
                    "collision_events": collision_event_records,
                }

        finally:
            # -------------------------------------------------------------
            # Always clean up CARLA actors.
            # -------------------------------------------------------------
            for actor in actors:
                try:
                    if hasattr(actor, "stop"):
                        actor.stop()

                    actor.destroy()

                except Exception as exc:
                    LOGGER.warning(
                        "Actor cleanup failed: %s",
                        exc,
                    )