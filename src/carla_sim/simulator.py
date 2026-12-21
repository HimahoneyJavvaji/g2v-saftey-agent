"""Actual CARLA cut-in execution. No simulator fallback is provided."""
from __future__ import annotations

import logging
import math
import time
from typing import Any, Callable, Dict, List, Optional, Tuple

from src.scenario.feasibility import predicted_cut_in_gap_m
from src.scenario.schema import CutInScenario
from src.verification.distance import (
    bounding_box_geometry_from_vertices,
    euclidean_distance,
)
from src.verification.ttc import (
    longitudinal_closing_speed,
    cut_in_conflict_prediction,
    measure_projected_ttc,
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
    SpawnPairValidationError,
    build_spawn_pair_pool,
    resolve_spawn_pair,
    select_spawn_pair,
    spawn_vehicle,
    waypoint_ahead,
)
from .world import (
    WorldSettingsGuard,
    map_names_match,
    wait_for_world_ready,
)

LOGGER = logging.getLogger(__name__)
_ACTOR_CLEANUP_TIMEOUT_SECONDS = 5.0


def _cleanup_carla_actors(
    client: Any,
    actors: List[Any],
    configured_timeout_seconds: float,
) -> None:
    failures = []
    cleanup_timeout_seconds = min(
        float(configured_timeout_seconds),
        _ACTOR_CLEANUP_TIMEOUT_SECONDS,
    )
    try:
        client.set_timeout(cleanup_timeout_seconds)
    except Exception as exc:
        failures.append("could not set cleanup timeout: {}".format(exc))
        LOGGER.warning(
            "Could not set CARLA cleanup timeout to %.1f seconds; "
            "using the existing client timeout: %s",
            cleanup_timeout_seconds,
            exc,
        )

    try:
        unique_actors = []
        seen_actor_ids = set()
        for actor in actors:
            actor_id = getattr(actor, "id", None)
            identity = ("actor", actor_id) if actor_id is not None else (
                "object",
                id(actor),
            )
            if identity in seen_actor_ids:
                failure = "duplicate actor cleanup skipped actor_id={}".format(
                    actor_id
                )
                failures.append(failure)
                LOGGER.warning("CARLA %s", failure)
                continue
            seen_actor_ids.add(identity)
            unique_actors.append(actor)

        for actor in reversed(unique_actors):
            stop = getattr(actor, "stop", None)
            if not callable(stop):
                continue
            try:
                stop()
            except Exception as exc:
                failure = "stop failed actor_id={} type_id={}: {}".format(
                    getattr(actor, "id", None),
                    getattr(actor, "type_id", None),
                    exc,
                )
                failures.append(failure)
                LOGGER.warning(
                    "CARLA actor stop failed actor_id=%s type_id=%s: %s",
                    getattr(actor, "id", None),
                    getattr(actor, "type_id", None),
                    exc,
                )

        for actor in reversed(unique_actors):
            try:
                destroyed = actor.destroy()
                if destroyed is False:
                    failure = (
                        "destroy returned false actor_id={} type_id={}".format(
                            getattr(actor, "id", None),
                            getattr(actor, "type_id", None),
                        )
                    )
                    failures.append(failure)
                    LOGGER.warning(
                        "CARLA actor destroy returned false actor_id=%s "
                        "type_id=%s",
                        getattr(actor, "id", None),
                        getattr(actor, "type_id", None),
                    )
            except Exception as exc:
                failure = "destroy failed actor_id={} type_id={}: {}".format(
                    getattr(actor, "id", None),
                    getattr(actor, "type_id", None),
                    exc,
                )
                failures.append(failure)
                LOGGER.warning(
                    "CARLA actor destroy failed actor_id=%s type_id=%s: %s",
                    getattr(actor, "id", None),
                    getattr(actor, "type_id", None),
                    exc,
                )
    finally:
        try:
            client.set_timeout(float(configured_timeout_seconds))
        except Exception as exc:
            failures.append("could not restore client timeout: {}".format(exc))
            LOGGER.warning(
                "Could not restore CARLA client timeout to %.1f seconds: %s",
                configured_timeout_seconds,
                exc,
            )
    if failures:
        raise CarlaExecutionError(
            "actor_cleanup_failure",
            "CARLA actor cleanup failed: {}".format("; ".join(failures)),
            {"cleanup_failures": failures},
        )


class CarlaExecutionError(RuntimeError):
    """A categorized CARLA-side failure before a valid simulation result."""

    def __init__(
        self,
        category: str,
        reason: str,
        diagnostics: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(reason)
        self.category = category
        self.reason = reason
        self.diagnostics = diagnostics or {}

    def as_dict(self) -> Dict[str, Any]:
        return {
            "category": self.category,
            "reason": self.reason,
            "diagnostics": self.diagnostics,
        }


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


def _target_lane_resolution_status(
    center_gap_m: float,
    target_waypoint: Any,
) -> str:
    if target_waypoint is not None:
        return "resolved"
    if math.isfinite(center_gap_m) and center_gap_m > 0:
        return "target_waypoint_unavailable"
    return "invalid_target_projection_distance"


def _target_lane_identity_fields(
    target_lane_key: Optional[Tuple[int, int, int]],
) -> Dict[str, Optional[int]]:
    return {
        "npc_target_road_id": (
            target_lane_key[0] if target_lane_key is not None else None
        ),
        "npc_target_section_id": (
            target_lane_key[1] if target_lane_key is not None else None
        ),
    }


def _target_lane_entry_status(
    target_lane_key: Optional[Tuple[int, int, int]],
    entered_this_tick: bool,
    matches_target_lane: bool,
) -> str:
    if target_lane_key is None:
        return "unresolved_target_lane"
    if entered_this_tick:
        return "entered_this_tick"
    if matches_target_lane:
        return "shares_target_lane_identity"
    return "not_entered"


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
    target_npc_lane: Optional[Tuple[int, int, int]],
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
            "matches_target_lane_identity": (
                target_npc_lane is not None
                and current_npc_lane == target_npc_lane
            ),
            "matches_ego_lane_identity": current_npc_lane == current_ego_lane,
        }
    ]
    if target_npc_lane is not None and current_npc_lane == target_npc_lane:
        events.append(
            {
                "event_type": "entered_target_lane_identity",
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
    def __init__(
        self,
        config: Dict[str, Any],
        on_spawn_pair_pool: Optional[Callable[[Dict[str, Any]], None]] = None,
    ) -> None:
        self.config = config
        self.on_spawn_pair_pool = on_spawn_pair_pool
        self._spawn_pool_ids: Dict[str, str] = {}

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
        if not map_names_match(world.get_map().name, requested_town):
            raise CarlaExecutionError(
                "map_mismatch",
                "CARLA loaded map {!r}, expected {!r}".format(
                    world.get_map().name,
                    requested_town,
                ),
            )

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
                bounds = self.config["scenario"]["bounds"]
                maximum_initial_distance_m = float(
                    bounds["initial_distance_m"][1]
                )
                maximum_route_length_m = (
                    max(
                        float(bounds["ego_speed_kmh"][1]),
                        float(bounds["npc_speed_kmh"][1]),
                    )
                    / 3.6
                    * float(bounds["cut_in_time_s"][1])
                )
                spawn_pool = build_spawn_pair_pool(
                    world_map,
                    carla,
                    int(self.config["scenario"]["ego_lane"]),
                    int(self.config["scenario"]["npc_lane"]),
                    maximum_initial_distance_m,
                    maximum_route_length_m,
                    float(
                        self.config.get("spawn_pair_pool", {}).get(
                            "waypoint_spacing_m",
                            2.0,
                        )
                    ),
                )
                spawn_pool_data = spawn_pool.as_dict()
                if self.on_spawn_pair_pool is not None:
                    self.on_spawn_pair_pool(spawn_pool_data)
                map_key = world_map.name.replace("\\", "/").rstrip("/")
                prior_pool_id = self._spawn_pool_ids.get(map_key)
                if prior_pool_id is not None and prior_pool_id != spawn_pool.pool_id:
                    raise SpawnPairValidationError(
                        "spawn_pool_changed",
                        "The validated CARLA spawn-pair pool changed during "
                        "this experiment; refusing to mix pool definitions",
                        {
                            "prior_pool_id": prior_pool_id,
                            "current_pool_id": spawn_pool.pool_id,
                            "map_name": world_map.name,
                        },
                    )
                self._spawn_pool_ids[map_key] = spawn_pool.pool_id

                route_lookahead_m = (
                    max(
                        kmh_to_mps(scenario.ego_speed_kmh),
                        kmh_to_mps(scenario.npc_speed_kmh),
                    )
                    * float(scenario.cut_in_time_s)
                )
                pair = select_spawn_pair(spawn_pool, seed)
                spawn_diagnostics = {
                    "spawn_pair_id": pair.pair_id,
                    "spawn_pair_pool": spawn_pool_data,
                }
                try:
                    ego_waypoint, _, npc_transform = resolve_spawn_pair(
                        pair,
                        scenario,
                        carla,
                        route_lookahead_m,
                    )
                    npc_target_lane_side = (
                        "right" if pair.npc_lane_side == "left" else "left"
                    )
                    initial_target_lane_waypoint = waypoint_ahead(
                        ego_waypoint,
                        float(scenario.initial_distance_m),
                        ego_waypoint,
                    )
                except SpawnPairValidationError as error:
                    error.diagnostics.update(spawn_diagnostics)
                    raise
                except RuntimeError as error:
                    raise CarlaExecutionError(
                        "scenario_spawn_pair_infeasible",
                        str(error),
                        spawn_diagnostics,
                    ) from error
                spawn_diagnostics["scenario_geometry"] = {
                    "npc_lane_side_from_ego": pair.npc_lane_side,
                    "initial_route_gap_m": float(scenario.initial_distance_m),
                    "estimated_gap_at_cut_in_m": (
                        predicted_cut_in_gap_m(
                            float(scenario.initial_distance_m),
                            float(scenario.ego_speed_kmh),
                            float(scenario.npc_speed_kmh),
                            float(scenario.cut_in_time_s),
                        )
                    ),
                    "validated_route_distance_m": (
                        float(scenario.initial_distance_m)
                        + route_lookahead_m
                    ),
                    "target_lane_at_npc_position": _waypoint_record(
                        initial_target_lane_waypoint
                    ),
                }
                ego_transform = pair.ego_transform

                # ---------------------------------------------------------
                # Spawn ego vehicle.
                # ---------------------------------------------------------
                try:
                    ego = spawn_vehicle(
                        world,
                        self.config["carla"]["ego_blueprint"],
                        ego_transform,
                    )
                except RuntimeError as error:
                    raise CarlaExecutionError(
                        "ego_actor_spawn_failure",
                        str(error),
                        spawn_diagnostics,
                    ) from error
                actors.append(ego)

                # ---------------------------------------------------------
                # Spawn NPC vehicle.
                # ---------------------------------------------------------
                try:
                    npc = spawn_vehicle(
                        world,
                        self.config["carla"]["npc_blueprint"],
                        npc_transform,
                    )
                except RuntimeError as error:
                    raise CarlaExecutionError(
                        "npc_actor_spawn_failure",
                        str(error),
                        spawn_diagnostics,
                    ) from error
                actors.append(npc)

                # ---------------------------------------------------------
                # Collision sensor.
                # ---------------------------------------------------------
                collision_bp = world.get_blueprint_library().find(
                    "sensor.other.collision"
                )

                try:
                    sensor = world.spawn_actor(
                        collision_bp,
                        carla.Transform(),
                        attach_to=ego,
                    )
                except RuntimeError as error:
                    raise CarlaExecutionError(
                        "collision_sensor_spawn_failure",
                        str(error),
                        spawn_diagnostics,
                    ) from error

                if sensor is None:
                    raise CarlaExecutionError(
                        "collision_sensor_spawn_failure",
                        "Could not spawn collision sensor",
                        spawn_diagnostics,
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
                npc_target_lane_id = initial_target_lane_waypoint.lane_id
                npc_target_lane_key = _waypoint_identity(
                    initial_target_lane_waypoint
                )
                npc_target_lane_record = _waypoint_record(
                    initial_target_lane_waypoint
                )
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
                    ego_control_location = ego.get_location()
                    npc_control_location = npc.get_location()
                    ego_control_forward = (
                        ego.get_transform().get_forward_vector()
                    )
                    control_gap_m = (
                        (npc_control_location.x - ego_control_location.x)
                        * ego_control_forward.x
                        + (npc_control_location.y - ego_control_location.y)
                        * ego_control_forward.y
                    )
                    npc_target_waypoint = None
                    if math.isfinite(control_gap_m) and control_gap_m > 0:
                        try:
                            npc_target_waypoint = waypoint_ahead(
                                ego_waypoint_for_control,
                                control_gap_m,
                                ego_waypoint_for_control,
                            )
                        except RuntimeError:
                            npc_target_waypoint = None
                    control_maneuver_status, control_failure_reason = apply_npc_control(
                        npc,
                        world_map,
                        kmh_to_mps(scenario.npc_speed_kmh),
                        elapsed,
                        scenario.cut_in_time_s,
                        npc_target_waypoint,
                        npc_maneuver_status,
                        npc_target_lane_side,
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
                    npc_shares_ego_lane_identity = npc_lane_key == ego_lane_key

                    forward = ego_transform.get_forward_vector()
                    right = ego_transform.get_right_vector()

                    # -----------------------------------------------------
                    # Relative position and velocity.
                    # -----------------------------------------------------
                    relative_position = (
                        npc_location.x - ego_location.x,
                        npc_location.y - ego_location.y,
                    )
                    center_gap_m = (
                        relative_position[0] * forward.x
                        + relative_position[1] * forward.y
                    )
                    target_waypoint = None
                    if math.isfinite(center_gap_m) and center_gap_m > 0:
                        try:
                            target_waypoint = waypoint_ahead(
                                ego_waypoint_now,
                                center_gap_m,
                                ego_waypoint_now,
                            )
                        except RuntimeError:
                            target_waypoint = None
                    target_lane_resolution_status = (
                        _target_lane_resolution_status(
                            center_gap_m,
                            target_waypoint,
                        )
                    )
                    npc_target_lane_key = (
                        _waypoint_identity(target_waypoint)
                        if target_waypoint is not None
                        else None
                    )
                    npc_target_lane_id = (
                        target_waypoint.lane_id
                        if target_waypoint is not None
                        else None
                    )
                    npc_target_lane_record = (
                        _waypoint_record(target_waypoint)
                        if target_waypoint is not None
                        else None
                    )
                    npc_matches_target_lane_identity = (
                        npc_target_lane_key is not None
                        and npc_lane_key == npc_target_lane_key
                    )
                    npc_lane_transition_events = _lane_transition_evidence(
                        prior_npc_lane_key,
                        npc_lane_key,
                        ego_lane_key,
                        npc_target_lane_key,
                        elapsed,
                    )
                    npc_entered_ego_lane_this_tick = any(
                        event["event_type"]
                        == "entered_ego_lane_identity"
                        for event in npc_lane_transition_events
                    )
                    npc_entered_target_lane_this_tick = any(
                        event["event_type"]
                        == "entered_target_lane_identity"
                        for event in npc_lane_transition_events
                    )
                    if (
                        npc_transition_start_s is None
                        and npc_maneuver_status == "in_progress"
                        and prior_npc_lane_key is not None
                        and prior_npc_lane_key != npc_lane_key
                        and npc_matches_target_lane_identity
                    ):
                        npc_transition_start_s = elapsed
                    previous_npc_lane_key = npc_lane_key

                    relative_velocity = (
                        npc_velocity.x - ego_velocity.x,
                        npc_velocity.y - ego_velocity.y,
                    )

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
                    ttc_measurement = measure_projected_ttc(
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
                        max(0.0, scenario.simulation_duration_s - elapsed),
                    )
                    relative_longitudinal_m = cut_in_prediction.relative_longitudinal_m
                    relative_lateral_m = cut_in_prediction.relative_lateral_m
                    cut_in_path_status = cut_in_path_entry_status(
                        npc_waypoint_now,
                        ego_waypoint_now,
                        target_waypoint,
                        npc_transition_start_s is not None,
                        relative_longitudinal_m,
                        float(scenario.initial_distance_m),
                        relative_lateral_m,
                        (
                            float(target_waypoint.lane_width)
                            if target_waypoint is not None
                            else None
                        ),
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
                            "ttc_s": ttc_measurement.ttc_s,
                            "legacy_ttc_s": ttc_measurement.ttc_s,
                            "ttc_metric": "projected_longitudinal_ttc_s",
                            "ttc_status": ttc_measurement.status,
                            "ttc_reason": ttc_measurement.reason,
                            "ttc_longitudinal_gap_m": ttc_measurement.longitudinal_gap_m,
                            "ttc_lateral_gap_m": ttc_measurement.lateral_gap_m,
                            "ttc_lateral_corridor_m": float(
                                self.config["safety"].get(
                                    "ttc_lateral_corridor_m",
                                    2.5,
                                )
                            ),
                            "cut_in_ttc_s": (
                                _finite_number(cut_in_prediction.ttc_s)
                                if cut_in_prediction.ttc_s is not None
                                else None
                            ),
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
                                    max(0.0, scenario.simulation_duration_s - elapsed)
                                ),
                                "cut_in_ttc_prediction_time_horizon_s": float(
                                    max(0.0, scenario.simulation_duration_s - elapsed)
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
                                "npc_target_lane_resolution_status": (
                                    target_lane_resolution_status
                                ),
                                "ego_waypoint": ego_waypoint_record,
                                "npc_waypoint": npc_waypoint_record,
                                "npc_target_lane": npc_target_lane_record,
                                **_target_lane_identity_fields(
                                    npc_target_lane_key
                                ),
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
                                "npc_entered_target_lane_identity_this_tick": (
                                    npc_entered_target_lane_this_tick
                                ),
                                "npc_target_lane_entry_status": (
                                    _target_lane_entry_status(
                                        npc_target_lane_key,
                                        npc_entered_target_lane_this_tick,
                                        npc_matches_target_lane_identity,
                                    )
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
                                    "unresolved_target_lane"
                                    if npc_target_lane_key is None
                                    else "target_lane_waypoint_identity_at_npc_station_"
                                    "and_verified_path_entry"
                                ),
                                "npc_lane_transition_start_s": npc_transition_start_s,
                                "npc_lane_transition_reached_s": npc_transition_reached_s,
                                "npc_cut_in_completed": npc_cut_in_completed,
                                "npc_maneuver_start_s": npc_maneuver_start_s,
                                "npc_cut_in_status": cut_in_path_status,
                                "npc_cut_in_completion_basis": (
                                    "target_lane_identity_at_npc_station_and_"
                                    "positive_longitudinal_gap_within_initial_distance"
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
                    "spawn_pair_id": pair.pair_id,
                    "spawn_pair_pool": spawn_pool_data,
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
            _cleanup_carla_actors(
                client,
                actors,
                float(self.config["carla"]["timeout_seconds"]),
            )