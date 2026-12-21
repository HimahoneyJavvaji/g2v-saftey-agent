import hashlib
import json
from types import SimpleNamespace

import pytest

from src.carla_sim.vehicles import (
    adjacent_driving_lane,
    build_spawn_pair_pool,
    lane_offset,
    resolve_spawn_pair,
    select_spawn_pair,
    SpawnPairValidationError,
    validate_spawn_ahead,
    validate_adjacent_lane_route,
    validate_spawn_separation,
    waypoint_ahead,
    waypoints_same_direction,
)


class FakeWaypoint:
    def __init__(
        self,
        road_id=1,
        section_id=1,
        lane_type="LaneType.Driving",
        lane_id=1,
        forward=(1.0, 0.0),
        location=(0.0, 0.0),
        is_junction=False,
    ):
        self.road_id = road_id
        self.section_id = section_id
        self.lane_type = lane_type
        self.lane_id = lane_id
        self.is_junction = is_junction
        self.s = float(location[0])
        self.left = None
        self.right = None
        self.next_waypoints = []
        self.transform = SimpleNamespace(
            location=SimpleNamespace(
                x=location[0],
                y=location[1],
                z=0.0,
            ),
            rotation=SimpleNamespace(pitch=0.0, yaw=0.0, roll=0.0),
            get_forward_vector=lambda: SimpleNamespace(
                x=forward[0],
                y=forward[1],
            ),
        )

    def get_left_lane(self):
        return self.left

    def get_right_lane(self):
        return self.right

    def next(self, distance):
        current = self
        travelled = 0.0
        while current.next_waypoints:
            if len(current.next_waypoints) != 1:
                return list(current.next_waypoints)
            candidate = current.next_waypoints[0]
            start = current.transform.location
            end = candidate.transform.location
            segment = (
                (end.x - start.x) ** 2 + (end.y - start.y) ** 2
            ) ** 0.5
            if segment <= 0:
                return [candidate]
            travelled += segment
            current = candidate
            if travelled >= distance:
                return [current]
        return [current] if travelled > 0 else []


def test_lane_offset_accepts_cross_section_lane_on_same_road() -> None:
    source = FakeWaypoint()
    source.right = FakeWaypoint(section_id=2)
    assert lane_offset(source, 1, source) is source.right


def test_spawn_separation_rejects_overlapping_transforms() -> None:
    transform = SimpleNamespace(location=SimpleNamespace(x=1.0, y=2.0))
    with pytest.raises(RuntimeError):
        validate_spawn_separation(transform, transform)


def test_adjacent_lane_uses_valid_left_lane_when_right_is_invalid() -> None:
    source = FakeWaypoint()
    source.right = FakeWaypoint(lane_type="LaneType.Sidewalk")
    source.left = FakeWaypoint()
    assert adjacent_driving_lane(source, source) is source.left


def test_adjacent_lane_skips_opposing_direction_candidate() -> None:
    source = FakeWaypoint()
    source.left = FakeWaypoint(lane_id=-1, forward=(-1.0, 0.0))
    source.right = FakeWaypoint(lane_id=2, forward=(1.0, 0.0))

    assert adjacent_driving_lane(source, source) is source.right


def test_same_direction_check_rejects_crossing_traffic_heading():
    source = FakeWaypoint()
    crossing = FakeWaypoint(forward=(0.0, 1.0))

    assert not waypoints_same_direction(source, crossing)


def test_adjacent_lane_rejects_opposing_direction_only_candidate() -> None:
    source = FakeWaypoint()
    source.left = FakeWaypoint(lane_id=-1, forward=(-1.0, 0.0))
    source.right = FakeWaypoint(lane_type="LaneType.Sidewalk")

    with pytest.raises(RuntimeError, match="same-direction"):
        adjacent_driving_lane(source, source)


def test_npc_waypoint_and_spawn_validation_require_ahead_position() -> None:
    ego_lane = FakeWaypoint(location=(0.0, 0.0))
    npc_lane = FakeWaypoint(lane_id=2, location=(0.0, 3.5))
    npc_ahead = FakeWaypoint(lane_id=2, location=(15.0, 3.5))
    npc_lane.next_waypoints = [npc_ahead]

    selected = waypoint_ahead(npc_lane, 15.0, ego_lane)
    assert selected is npc_ahead

    def spawn_transform(x, y, forward=(1.0, 0.0)):
        return SimpleNamespace(
            location=SimpleNamespace(x=x, y=y),
            get_forward_vector=lambda: SimpleNamespace(
                x=forward[0],
                y=forward[1],
            ),
        )

    measured_gap = validate_spawn_ahead(
        spawn_transform(0.0, 0.0),
        spawn_transform(15.0, 3.5),
    )
    assert measured_gap == pytest.approx(15.0)


def test_waypoint_ahead_accepts_continuous_route_after_a_curve():
    source = FakeWaypoint(location=(0.0, 0.0))
    after_curve = FakeWaypoint(
        forward=(0.0, 1.0),
        location=(0.0, 15.0),
    )
    source.next_waypoints = [after_curve]

    assert waypoint_ahead(source, 15.0, source) is after_curve


def test_npc_spawn_validation_rejects_opposite_heading_or_behind_position() -> None:
    def spawn_transform(x, y, forward):
        return SimpleNamespace(
            location=SimpleNamespace(x=x, y=y),
            get_forward_vector=lambda: SimpleNamespace(x=forward[0], y=forward[1]),
        )

    ego = spawn_transform(0.0, 0.0, (1.0, 0.0))
    with pytest.raises(RuntimeError, match="opposes"):
        validate_spawn_ahead(ego, spawn_transform(15.0, 3.5, (-1.0, 0.0)))
    with pytest.raises(RuntimeError, match="ahead"):
        validate_spawn_ahead(ego, spawn_transform(-15.0, 3.5, (1.0, 0.0)))


def _parallel_lane_routes(length=8):
    ego_route = [
        FakeWaypoint(lane_id=1, location=(index * 4.0, 0.0))
        for index in range(length)
    ]
    npc_route = [
        FakeWaypoint(lane_id=2, location=(index * 4.0, 3.5))
        for index in range(length)
    ]
    for index, (ego, npc) in enumerate(zip(ego_route, npc_route)):
        ego.right = npc
        npc.left = ego
        if index + 1 < length:
            ego.next_waypoints = [ego_route[index + 1]]
            npc.next_waypoints = [npc_route[index + 1]]
    return ego_route, npc_route


def test_spawn_route_rejects_pair_too_close_to_junction():
    ego_route, npc_route = _parallel_lane_routes()
    ego_route[0].is_junction = True

    with pytest.raises(RuntimeError, match="junction"):
        validate_adjacent_lane_route(ego_route[0], npc_route[0], 4.0)


def test_spawn_route_rejects_discontinuous_adjacent_lane_successors():
    ego_route, npc_route = _parallel_lane_routes()
    npc_route[1].next_waypoints = []

    with pytest.raises(RuntimeError, match="terminates or branches"):
        validate_adjacent_lane_route(ego_route[0], npc_route[0], 8.0)


def test_spawn_route_accepts_sufficient_parallel_non_junction_segment():
    ego_route, npc_route = _parallel_lane_routes()

    validate_adjacent_lane_route(ego_route[0], npc_route[0], 8.0)


def test_spawn_route_accepts_continuous_road_and_section_transitions():
    ego_route, npc_route = _parallel_lane_routes()
    ego_route[1].road_id = 10
    ego_route[1].section_id = 2
    npc_route[1].road_id = 10
    npc_route[1].section_id = 2
    ego_route[1].right = npc_route[1]
    npc_route[1].left = ego_route[1]

    validate_adjacent_lane_route(ego_route[0], npc_route[0], 8.0)


def test_spawn_route_rejects_pair_that_switches_adjacent_sides():
    ego_route, npc_route = _parallel_lane_routes()
    ego_route[1].right = None
    ego_route[1].left = npc_route[1]
    npc_route[1].left = None
    npc_route[1].right = ego_route[1]

    with pytest.raises(RuntimeError, match="diverge"):
        validate_adjacent_lane_route(ego_route[0], npc_route[0], 8.0)


def test_spawn_pair_pool_uses_valid_left_lane_if_right_is_non_driving():
    ego_route, _ = _parallel_lane_routes(60)
    left_lane = FakeWaypoint(
        lane_id=-1,
        location=(0.0, -3.5),
    )
    ego_route[0].left = left_lane
    ego_route[0].right = FakeWaypoint(
        lane_id=2,
        lane_type="LaneType.Shoulder",
        location=(0.0, 3.5),
    )
    left_route = [
        FakeWaypoint(lane_id=-1, location=(index * 4.0, -3.5))
        for index in range(60)
    ]
    for index in range(59):
        left_route[index].next_waypoints = [left_route[index + 1]]
    left_route[0] = left_lane
    left_lane.next_waypoints = [left_route[1]]
    left_lane.right = ego_route[0]
    for index in range(1, len(left_route)):
        left_route[index].right = ego_route[min(index, len(ego_route) - 1)]
        ego_route[min(index, len(ego_route) - 1)].left = left_route[index]
    world_map = FakeMap([ego_route[0]])

    pool = build_spawn_pair_pool(world_map, FakeCarla, 1, 2, 5.0, 8.0)

    assert len(pool.pairs) == 1
    assert pool.pairs[0].npc_lane_side == "left"
    assert pool.diagnostics["rejected_by_category"]["adjacent_lane_not_driving"] >= 1


class FakeTransform:
    def __init__(self, location, rotation):
        self.location = location
        self.rotation = rotation

    def get_forward_vector(self):
        return SimpleNamespace(x=1.0, y=0.0, z=0.0)


class FakeCarla:
    @staticmethod
    def Location(x, y, z):
        return SimpleNamespace(x=x, y=y, z=z)

    Transform = FakeTransform


class FakeMap:
    name = "TownTest"

    def __init__(self, waypoints, spawn_point_count=2):
        if not isinstance(waypoints, list):
            waypoints = [waypoints]
        self.waypoints = waypoints
        self.spawn_points = [
            SimpleNamespace(location=SimpleNamespace(x=index, y=0.0, z=0.0))
            for index in range(spawn_point_count)
        ]

    def get_spawn_points(self):
        return self.spawn_points

    def get_waypoint(self, _location, project_to_road=True):
        assert project_to_road
        return self.waypoints[0]

    def generate_waypoints(self, _spacing):
        return list(self.waypoints)


def _spawn_pool_fixture(route_length=60):
    ego_route, npc_route = _parallel_lane_routes(route_length)
    ego_route[0].left = FakeWaypoint(
        lane_id=-1,
        forward=(-1.0, 0.0),
        location=(0.0, -3.5),
    )
    return FakeMap([ego_route[0]]), ego_route, npc_route


def test_spawn_pair_pool_is_stable_and_uses_configured_adjacent_lane():
    world_map, ego_route, npc_route = _spawn_pool_fixture()

    first = build_spawn_pair_pool(world_map, FakeCarla, 1, 2, 5.0, 8.0)
    second = build_spawn_pair_pool(world_map, FakeCarla, 1, 2, 5.0, 8.0)
    map_alias = FakeMap([ego_route[0]])
    map_alias.name = "/Game/Carla/Maps/TownTest"
    aliased = build_spawn_pair_pool(map_alias, FakeCarla, 1, 2, 5.0, 8.0)

    assert first.pool_id == second.pool_id
    assert first.pool_id == aliased.pool_id
    assert first.pairs[0].ego_waypoint is ego_route[0]
    assert first.pairs[0].npc_lane_waypoint is npc_route[0]
    assert first.pairs[0].npc_lane_side == "right"
    assert first.pairs[0].route_signature
    assert first.diagnostics["valid_pair_count"] == 1
    assert first.as_dict()["validated_corridor_length_m"] == 13.0
    assert first.as_dict()["fingerprint"]["validated_corridor_length_m"] == 13.0
    assert first.pairs[0].validation_signature == second.pairs[0].validation_signature
    fingerprint = first.as_dict()["fingerprint"]
    assert json.loads(json.dumps(fingerprint)) == fingerprint
    assert hashlib.sha256(
        json.dumps(fingerprint, sort_keys=True).encode("utf-8")
    ).hexdigest()[:16] == first.pool_id


def test_spawn_pair_selection_is_shared_for_matching_run_seed():
    world_map, _, _ = _spawn_pool_fixture()
    pool = build_spawn_pair_pool(world_map, FakeCarla, 1, 2, 5.0, 8.0)
    methods = (
        "random",
        "search_only",
        "llm_only",
        "scenic_dsl",
        "chatscene",
        "proposed",
    )
    run_seed = 193847
    selected_ids = {
        method: select_spawn_pair(pool, run_seed).pair_id
        for method in methods
    }

    assert len(set(selected_ids.values())) == 1


def test_spawn_pair_fingerprint_covers_road_transition_topology():
    first_map, first_ego_route, _ = _spawn_pool_fixture()
    first = build_spawn_pair_pool(first_map, FakeCarla, 1, 2, 5.0, 8.0)
    first_ego_route[1].road_id = 11
    first_ego_route[1].section_id = 3
    changed = build_spawn_pair_pool(first_map, FakeCarla, 1, 2, 5.0, 8.0)

    assert first.pool_id != changed.pool_id


def test_spawn_pair_pool_reports_route_failure_category():
    world_map, _, _ = _spawn_pool_fixture(route_length=2)

    with pytest.raises(SpawnPairValidationError) as error:
        build_spawn_pair_pool(world_map, FakeCarla, 1, 2, 5.0, 8.0)

    assert error.value.category == "no_feasible_spawn_pairs"
    assert error.value.diagnostics["rejected_by_category"]["route_infeasible"] == 1


def test_spawn_pair_resolution_rechecks_scenario_route_length():
    world_map, _, _ = _spawn_pool_fixture()
    pool = build_spawn_pair_pool(world_map, FakeCarla, 1, 2, 5.0, 8.0)
    scenario = SimpleNamespace(
        initial_distance_m=5.0,
        ego_speed_kmh=30.0,
        npc_speed_kmh=30.0,
        cut_in_time_s=2.0,
    )

    with pytest.raises(SpawnPairValidationError) as error:
        resolve_spawn_pair(pool.pairs[0], scenario, FakeCarla, 300.0)

    assert error.value.category == "scenario_spawn_pair_infeasible"


def test_spawn_pair_resolution_rejects_npc_predicted_to_fall_behind():
    world_map, _, _ = _spawn_pool_fixture()
    pool = build_spawn_pair_pool(world_map, FakeCarla, 1, 2, 5.0, 40.0)
    scenario = SimpleNamespace(
        initial_distance_m=5.0,
        ego_speed_kmh=60.0,
        npc_speed_kmh=15.0,
        cut_in_time_s=2.0,
    )

    with pytest.raises(SpawnPairValidationError) as error:
        resolve_spawn_pair(pool.pairs[0], scenario, FakeCarla, 40.0)

    assert error.value.category == "scenario_spawn_pair_infeasible"
    assert error.value.diagnostics["estimated_gap_at_cut_in_m"] < 0


def test_spawn_pair_resolution_accepts_valid_scenario_parameters():
    world_map, _, _ = _spawn_pool_fixture()
    pool = build_spawn_pair_pool(world_map, FakeCarla, 1, 2, 5.0, 40.0)
    scenario = SimpleNamespace(
        initial_distance_m=5.0,
        ego_speed_kmh=30.0,
        npc_speed_kmh=30.0,
        cut_in_time_s=2.0,
    )

    ego_waypoint, npc_waypoint, npc_transform = resolve_spawn_pair(
        pool.pairs[0],
        scenario,
        FakeCarla,
        20.0,
    )

    assert ego_waypoint is pool.pairs[0].ego_waypoint
    assert npc_waypoint is not None
    assert npc_transform is not None
