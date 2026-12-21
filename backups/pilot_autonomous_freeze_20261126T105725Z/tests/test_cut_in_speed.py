from types import SimpleNamespace

import pytest
from src.carla_sim.cut_in import (
    _lane_toward,
    apply_npc_control,
    cut_in_path_entry_status,
    longitudinal_control,
    traffic_manager_speed_difference,
    transition_maneuver_status,
)


def waypoint(road_id, section_id, lane_id, forward=(1.0, 0.0)):
    result = SimpleNamespace(
        road_id=road_id,
        section_id=section_id,
        lane_id=lane_id,
        lane_type="LaneType.Driving",
        transform=SimpleNamespace(
            location=SimpleNamespace(x=float(road_id), y=float(lane_id)),
            get_forward_vector=lambda: SimpleNamespace(
                x=forward[0],
                y=forward[1],
            )
        ),
        left=None,
        right=None,
        next_waypoints=[],
        is_junction=False,
    )
    result.get_left_lane = lambda: result.left
    result.get_right_lane = lambda: result.right
    result.next = lambda _distance: result.next_waypoints
    return result


def test_tm_speed_difference_matches_absolute_target():
    assert traffic_manager_speed_difference(40, 50) == pytest.approx(20)
    assert traffic_manager_speed_difference(60, 50) == pytest.approx(-20)


def test_tm_speed_difference_clamped_and_validated():
    assert traffic_manager_speed_difference(200, 50) == -100
    assert traffic_manager_speed_difference(1, 50) == pytest.approx(98)
    with pytest.raises(ValueError):
        traffic_manager_speed_difference(20, 0)


def test_longitudinal_control_bounds_throttle_and_brake():
    assert longitudinal_control(10.0, 0.0) == (0.9, 0.0)
    assert longitudinal_control(10.0, 15.0) == (0.0, 0.6)


def test_target_lane_resolution_accepts_continuous_road_identity_changes():
    current = waypoint(19, 0, 1)
    target = waypoint(20, 1, -1)
    current.left = target
    assert _lane_toward(current, target) is target

    same_numeric_lane_on_another_road = waypoint(20, 0, 1)
    with pytest.raises(RuntimeError, match="adjacent driving lane"):
        _lane_toward(current, same_numeric_lane_on_another_road)


def test_target_lane_resolution_obeys_validated_side():
    current = waypoint(19, 0, 1)
    target = waypoint(20, 1, -1)
    wrong_side = waypoint(20, 1, 2)
    current.left = target
    current.right = wrong_side

    assert _lane_toward(current, target, "left") is target
    with pytest.raises(RuntimeError, match="adjacent driving lane"):
        _lane_toward(current, target, "right")


def test_target_lane_resolution_rejects_opposing_direction_neighbor():
    current = waypoint(19, 0, 1)
    target = waypoint(19, 0, -1)
    current.left = waypoint(19, 0, -1, forward=(-1.0, 0.0))

    with pytest.raises(RuntimeError, match="adjacent driving lane"):
        _lane_toward(current, target)


def test_npc_control_follows_target_lane_across_road_transition():
    current = waypoint(19, 0, 1)
    target = waypoint(20, 1, -1)
    next_target = waypoint(21, 0, -1)
    current.left = target
    target.next_waypoints = [next_target]

    class FakeVehicle:
        def __init__(self):
            self.location = SimpleNamespace(x=0.0, y=0.0)
            self.transform = SimpleNamespace(
                get_forward_vector=lambda: SimpleNamespace(x=1.0, y=0.0)
            )
            self.control = SimpleNamespace(
                throttle=0.0,
                brake=0.0,
                steer=0.0,
            )

        def get_location(self):
            return self.location

        def get_transform(self):
            return self.transform

        def get_velocity(self):
            return SimpleNamespace(x=0.0, y=0.0)

        def get_control(self):
            return self.control

        def apply_control(self, control):
            self.control = control

    class FakeMap:
        def get_waypoint(self, _location, project_to_road=True):
            assert project_to_road
            return current

    vehicle = FakeVehicle()
    status, reason = apply_npc_control(
        vehicle,
        FakeMap(),
        8.0,
        4.0,
        4.0,
        target,
        target_lane_side="left",
    )

    assert status == "in_progress"
    assert reason is None


def test_unreachable_npc_target_reports_failure_and_stops_vehicle():
    current = waypoint(19, 0, 1)
    target = waypoint(19, 0, -1)
    current.left = waypoint(19, 0, -1, forward=(-1.0, 0.0))

    class FakeVehicle:
        def __init__(self):
            self.location = SimpleNamespace(x=0.0, y=0.0)
            self.transform = SimpleNamespace(
                get_forward_vector=lambda: SimpleNamespace(x=1.0, y=0.0)
            )
            self.control = SimpleNamespace(
                throttle=0.5,
                brake=0.0,
                steer=0.0,
            )

        def get_location(self):
            return self.location

        def get_transform(self):
            return self.transform

        def get_velocity(self):
            return SimpleNamespace(x=0.0, y=0.0)

        def get_control(self):
            return self.control

        def apply_control(self, control):
            self.control = control

    class FakeMap:
        def get_waypoint(self, _location, project_to_road=True):
            return current

    vehicle = FakeVehicle()
    status, reason = apply_npc_control(
        vehicle,
        FakeMap(),
        8.0,
        4.0,
        4.0,
        target,
    )

    assert status == "failed"
    assert "adjacent driving lane" in reason
    assert vehicle.control.throttle == 0.0
    assert vehicle.control.brake == 1.0


def test_maneuver_state_transitions_and_terminal_states():
    status = transition_maneuver_status("not_started", "trigger")
    assert status == "in_progress"
    assert transition_maneuver_status(status, "complete") == "completed"
    assert transition_maneuver_status("not_started", "fail") == "failed"
    assert transition_maneuver_status("failed", "trigger") == "failed"


def test_cut_in_completion_uses_target_identity_and_nearby_ahead_gap():
    npc = waypoint(19, 0, -1)
    ego = waypoint(19, 0, -1)
    target = waypoint(19, 0, -1)

    assert cut_in_path_entry_status(
        npc, ego, target, True, 9.0, 15.0
    ) == "entered_ego_path"
    assert cut_in_path_entry_status(
        npc, ego, target, True, 50.0, 15.0
    ) == "gap_exceeds_initial_distance"
    assert cut_in_path_entry_status(
        npc, ego, target, True, -2.0, 15.0
    ) == "npc_not_ahead"
    assert cut_in_path_entry_status(
        waypoint(20, 0, -1), ego, target, True, 9.0, 15.0
    ) == "not_in_target_path"
    target_after_road_transition = waypoint(20, 1, -1)
    assert cut_in_path_entry_status(
        target_after_road_transition,
        waypoint(19, 0, -1),
        target_after_road_transition,
        True,
        9.0,
        15.0,
    ) == "entered_ego_path"
    assert cut_in_path_entry_status(
        npc, ego, target, False, 9.0, 15.0
    ) == "lane_transition_not_observed"
    assert cut_in_path_entry_status(
        npc, ego, target, True, 9.0, 15.0, 1.0, 3.5
    ) == "entered_ego_path"
    assert cut_in_path_entry_status(
        npc, ego, target, True, 9.0, 15.0, 2.0, 3.5
    ) == "outside_target_lane_geometry"
