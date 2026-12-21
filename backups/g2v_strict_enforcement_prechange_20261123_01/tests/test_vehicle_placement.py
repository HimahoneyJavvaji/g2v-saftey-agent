from types import SimpleNamespace

import pytest

from src.carla_sim.vehicles import (
    adjacent_driving_lane,
    build_spawn_pair_pool,
    lane_offset,
    resolve_spawn_pair,
    SpawnPairValidationError,
    validate_spawn_ahead,
    validate_adjacent_lane_route,
    validate_spawn_separation,
    waypoint_ahead,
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

    def next(self, _distance):
        return self.next_waypoints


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


def _parallel_lane_routes(length=4):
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
    npc_route[1].road_id = 2

    with pytest.raises(RuntimeError, match="terminates or branches"):
        validate_adjacent_lane_route(ego_route[0], npc_route[0], 8.0)


def test_spawn_route_accepts_sufficient_parallel_non_junction_segment():
    ego_route, npc_route = _parallel_lane_routes()

    validate_adjacent_lane_route(ego_route[0], npc_route[0], 8.0)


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

    def __init__(self, ego_waypoint, spawn_point_count=2):
        self.ego_waypoint = ego_waypoint
        self.spawn_points = [
            SimpleNamespace(location=SimpleNamespace(x=index, y=0.0, z=0.0))
            for index in range(spawn_point_count)
        ]

    def get_spawn_points(self):
        return self.spawn_points

    def get_waypoint(self, _location, project_to_road=True):
        assert project_to_road
        return self.ego_waypoint


def _spawn_pool_fixture(route_length=60):
    ego_route, npc_route = _parallel_lane_routes(route_length)
    ego_route[0].left = FakeWaypoint(
        lane_id=-1,
        forward=(-1.0, 0.0),
        location=(0.0, -3.5),
    )
    return FakeMap(ego_route[0]), ego_route, npc_route


def test_spawn_pair_pool_is_stable_and_uses_configured_adjacent_lane():
    world_map, ego_route, npc_route = _spawn_pool_fixture()

    first = build_spawn_pair_pool(world_map, FakeCarla, 1, 2, 5.0, 8.0)
    second = build_spawn_pair_pool(world_map, FakeCarla, 1, 2, 5.0, 8.0)
    map_alias = FakeMap(ego_route[0])
    map_alias.name = "/Game/Carla/Maps/TownTest"
    aliased = build_spawn_pair_pool(map_alias, FakeCarla, 1, 2, 5.0, 8.0)

    assert first.pool_id == second.pool_id
    assert first.pool_id == aliased.pool_id
    assert first.pairs[0].npc_lane_waypoint is npc_route[0]
    assert first.diagnostics["valid_pair_count"] == 2
    assert first.pairs[0].validation_signature == second.pairs[0].validation_signature


def test_spawn_pair_pool_reports_route_failure_category():
    world_map, _, _ = _spawn_pool_fixture(route_length=2)

    with pytest.raises(SpawnPairValidationError) as error:
        build_spawn_pair_pool(world_map, FakeCarla, 1, 2, 5.0, 8.0)

    assert error.value.category == "no_feasible_spawn_pairs"
    assert error.value.diagnostics["rejected_by_category"]["route_infeasible"] == 2


def test_spawn_pair_resolution_rechecks_scenario_route_length():
    world_map, _, _ = _spawn_pool_fixture()
    pool = build_spawn_pair_pool(world_map, FakeCarla, 1, 2, 5.0, 8.0)
    scenario = SimpleNamespace(initial_distance_m=5.0)

    with pytest.raises(SpawnPairValidationError) as error:
        resolve_spawn_pair(pool.pairs[0], scenario, FakeCarla, 300.0)

    assert error.value.category == "scenario_spawn_pair_infeasible"
