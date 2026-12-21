import logging

import pytest

from src.carla_sim.simulator import CarlaExecutionError, _cleanup_carla_actors


class FakeClient:
    def __init__(self):
        self.timeouts = []

    def set_timeout(self, timeout):
        self.timeouts.append(timeout)


class FakeActor:
    def __init__(self, actor_id, type_id, events, stop_error=None, destroy_error=None):
        self.id = actor_id
        self.type_id = type_id
        self.events = events
        self.stop_error = stop_error
        self.destroy_error = destroy_error

    def stop(self):
        self.events.append(("stop", self.id))
        if self.stop_error:
            raise RuntimeError(self.stop_error)

    def destroy(self):
        self.events.append(("destroy", self.id))
        if self.destroy_error:
            raise RuntimeError(self.destroy_error)
        return True


def test_cleanup_stops_all_listeners_before_reverse_order_destruction():
    client = FakeClient()
    events = []
    actors = [
        FakeActor(10, "vehicle.ego", events),
        FakeActor(11, "vehicle.npc", events),
        FakeActor(12, "sensor.other.collision", events),
    ]

    _cleanup_carla_actors(client, actors, configured_timeout_seconds=60.0)

    assert events == [
        ("stop", 12),
        ("stop", 11),
        ("stop", 10),
        ("destroy", 12),
        ("destroy", 11),
        ("destroy", 10),
    ]
    assert client.timeouts == [5.0, 60.0]


def test_cleanup_continues_after_stop_and_destroy_failures(caplog):
    client = FakeClient()
    events = []
    actors = [
        FakeActor(
            20,
            "vehicle.ego",
            events,
            destroy_error="simulator unavailable",
        ),
        FakeActor(
            21,
            "sensor.other.collision",
            events,
            stop_error="stream already closed",
        ),
    ]

    with caplog.at_level(logging.WARNING):
        with pytest.raises(CarlaExecutionError) as error:
            _cleanup_carla_actors(
                client,
                actors,
                configured_timeout_seconds=60.0,
            )

    assert error.value.category == "actor_cleanup_failure"
    assert events == [
        ("stop", 21),
        ("stop", 20),
        ("destroy", 21),
        ("destroy", 20),
    ]
    assert "actor stop failed actor_id=21" in caplog.text
    assert "actor destroy failed actor_id=20" in caplog.text
    assert client.timeouts == [5.0, 60.0]


def test_cleanup_deduplicates_actors_and_fails_closed(caplog):
    client = FakeClient()
    events = []
    actor = FakeActor(30, "sensor.other.collision", events)

    with caplog.at_level(logging.WARNING):
        with pytest.raises(CarlaExecutionError, match="duplicate actor cleanup"):
            _cleanup_carla_actors(
                client,
                [actor, actor],
                configured_timeout_seconds=60.0,
            )

    assert events == [("stop", 30), ("destroy", 30)]
    assert "duplicate actor cleanup skipped actor_id=30" in caplog.text
    assert client.timeouts == [5.0, 60.0]
