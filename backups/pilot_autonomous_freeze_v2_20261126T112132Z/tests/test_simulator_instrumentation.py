from types import SimpleNamespace

from src.carla_sim.simulator import (
    _collision_event_record,
    _lane_transition_evidence,
    _target_lane_entry_status,
    _target_lane_identity_fields,
    _target_lane_resolution_status,
)


def test_collision_event_record_keeps_raw_relative_time_and_actor_metadata():
    event = SimpleNamespace(
        timestamp=1004.5,
        other_actor=SimpleNamespace(id=17, type_id="vehicle.test"),
        normal_impulse=SimpleNamespace(x=1.0, y=2.0, z=3.0),
    )

    record = _collision_event_record(event, 1000.0)

    assert record == {
        "timestamp_raw_s": 1004.5,
        "timestamp_run_relative_s": 4.5,
        "other_actor_id": 17,
        "other_actor_type_id": "vehicle.test",
        "normal_impulse_world_n_s": {"x": 1.0, "y": 2.0, "z": 3.0},
    }


def test_collision_event_record_preserves_missing_metadata_as_null():
    record = _collision_event_record(
        SimpleNamespace(timestamp=None),
        1000.0,
    )

    assert record["timestamp_raw_s"] is None
    assert record["timestamp_run_relative_s"] is None
    assert record["other_actor_id"] is None
    assert record["other_actor_type_id"] is None
    assert record["normal_impulse_world_n_s"] is None


def test_target_lane_entry_is_separate_from_current_ego_identity():
    events = _lane_transition_evidence(
        (10, 0, -1),
        (20, 1, -2),
        (19, 0, -1),
        (20, 1, -2),
        3.5,
    )

    event_types = {event["event_type"] for event in events}
    assert "entered_target_lane_identity" in event_types
    assert "entered_ego_lane_identity" not in event_types


def test_unresolved_target_waypoint_is_preserved_as_null_without_lane_success():
    assert _target_lane_resolution_status(15.0, None) == (
        "target_waypoint_unavailable"
    )
    assert _target_lane_identity_fields(None) == {
        "npc_target_road_id": None,
        "npc_target_section_id": None,
    }
    assert _target_lane_entry_status(None, False, False) == (
        "unresolved_target_lane"
    )

    events = _lane_transition_evidence(
        (10, 0, -1),
        (20, 1, -2),
        (19, 0, -1),
        None,
        3.5,
    )
    assert not any(
        event["event_type"] == "entered_target_lane_identity"
        for event in events
    )


def test_target_lane_status_does_not_change_safety_observations():
    from src.verification.safety_verifier import verify_samples

    result = verify_samples(
        [
            {
                "timestamp_s": 1.0,
                "distance_m": 7.5,
                "ttc_s": 1.8,
                "collision": False,
                "npc_target_lane_id": None,
                "npc_target_road_id": None,
                "npc_target_section_id": None,
                "npc_target_lane_resolution_status": "target_waypoint_unavailable",
                "npc_target_lane_entry_status": "unresolved_target_lane",
            }
        ],
        collision=False,
        completed=True,
        thresholds={
            "critical_ttc_threshold_s": 1.0,
            "near_critical_ttc_threshold_s": 2.0,
        },
    )

    assert result.collision is False
    assert result.min_ttc_s == 1.8
    assert result.min_distance_m == 7.5
