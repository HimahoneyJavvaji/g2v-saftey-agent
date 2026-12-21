from types import SimpleNamespace

from src.carla_sim.simulator import _collision_event_record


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
