import csv
import hashlib
import json
import shutil
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace

import pytest

from src.config_loader import load_config
from src.carla_sim import simulator as simulator_module
from src.carla_sim.simulator import CarlaSimulator
from src.experiments import runner as runner_module
from src.experiments.runner import (
    ExperimentRunner,
    SpawnPairPoolConsistencyError,
)
from src.llm import client as client_module
from src.llm.client import OllamaClient, OllamaRequestTimeout
from src.scenario.schema import CutInScenario


def _pilot_config(tmp_path, monkeypatch):
    source = (
        Path(__file__).resolve().parents[1]
        / "config"
        / "pilot_g2v_improved.yaml"
    )
    config = load_config(source)
    config_dir = tmp_path / "config"
    config_dir.mkdir()
    shutil.copy2(source, config_dir / "config.yaml")
    monkeypatch.chdir(tmp_path)
    return config


def _spawn_pool_payload(signature=1.0):
    fingerprint = {
        "map_name": "Town10HD_Opt",
        "maximum_initial_distance_m": 40.0,
        "maximum_route_length_m": 173.3333333333,
        "pairs": [
            {
                "pair_id": "spawn-0001",
                "signature": [1.0, 2.0, 3.0, 4.0, signature, 6.0, 7.0, 8.0],
            }
        ],
    }
    pool_id = hashlib.sha256(
        json.dumps(fingerprint, sort_keys=True).encode("utf-8")
    ).hexdigest()[:16]
    return {
        "map_name": "Town10HD_Opt",
        "pool_id": pool_id,
        "pair_count": 1,
        "pair_ids": ["spawn-0001"],
        "maximum_initial_distance_m": 40.0,
        "maximum_route_length_m": 173.3333333333,
        "diagnostics": {},
        "fingerprint": fingerprint,
    }


class _FakeMap:
    name = "Town10HD_Opt"


class _FakeWorld:
    def get_map(self):
        return _FakeMap()

    def set_weather(self, _weather):
        pass


class _FakeClient:
    def __init__(self):
        self.world = _FakeWorld()

    def get_world(self):
        return self.world

    def set_timeout(self, _timeout):
        pass


class _FakeCarla:
    class WeatherParameters:
        ClearNoon = object()


def _wire_fake_carla(monkeypatch, pool_payload, resolve_pair, spawn_calls):
    pool = SimpleNamespace(
        pairs=[SimpleNamespace(pair_id="spawn-0001", ego_transform=object())],
        pool_id=pool_payload["pool_id"],
        as_dict=lambda: pool_payload,
    )
    monkeypatch.setattr(
        simulator_module,
        "connect",
        lambda _config: _FakeClient(),
    )
    monkeypatch.setattr(
        simulator_module,
        "import_carla",
        lambda: _FakeCarla,
    )
    monkeypatch.setattr(
        simulator_module,
        "wait_for_world_ready",
        lambda _world: None,
    )
    monkeypatch.setattr(
        simulator_module,
        "WorldSettingsGuard",
        lambda *_args: nullcontext(),
    )
    monkeypatch.setattr(
        simulator_module,
        "build_spawn_pair_pool",
        lambda *_args: pool,
    )
    monkeypatch.setattr(
        simulator_module,
        "resolve_spawn_pair",
        resolve_pair,
    )
    monkeypatch.setattr(
        simulator_module,
        "spawn_vehicle",
        lambda *_args: spawn_calls.append("spawn"),
    )


def _scenario():
    return CutInScenario(
        scenario_id="strict-pool-test",
        ego_speed_kmh=40,
        npc_speed_kmh=35,
        initial_distance_m=15,
        cut_in_time_s=4,
        traffic_density="low",
        weather="clear",
        simulation_duration_s=15,
    )


def test_spawn_pool_metadata_is_persisted_before_route_or_actor_creation(
    tmp_path,
    monkeypatch,
):
    config = _pilot_config(tmp_path, monkeypatch)
    runner = ExperimentRunner(
        config,
        experiment_id="pilot-pool-persist-test",
        seed=9101,
        experiment_role="pilot",
    )
    payload = _spawn_pool_payload()
    metadata_path = runner.metadata_path
    spawn_calls = []

    def stop_after_pool_registration(*_args):
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        record = metadata["spawn_pair_pools"]["Town10HD_Opt"]
        assert record["pool_id"] == payload["pool_id"]
        assert record["fingerprint"] == payload["fingerprint"]
        raise RuntimeError("stop after verifying pool persistence")

    _wire_fake_carla(
        monkeypatch,
        payload,
        stop_after_pool_registration,
        spawn_calls,
    )
    simulator = CarlaSimulator(
        config,
        on_spawn_pair_pool=runner._persist_spawn_pair_pool,
    )

    with pytest.raises(RuntimeError, match="verifying pool persistence"):
        simulator.run(_scenario(), seed=10)

    persisted_pool = json.loads(
        (runner.root / "spawn_pair_pool.json").read_text(encoding="utf-8")
    )
    assert persisted_pool["pools"]["Town10HD_Opt"]["pool_id"] == payload["pool_id"]
    assert spawn_calls == []


def test_changed_resume_pool_is_rejected_before_actor_spawning(
    tmp_path,
    monkeypatch,
):
    config = _pilot_config(tmp_path, monkeypatch)
    first = ExperimentRunner(
        config,
        experiment_id="pilot-pool-mismatch-test",
        seed=9101,
        experiment_role="pilot",
    )
    first._persist_spawn_pair_pool(_spawn_pool_payload())
    runner = ExperimentRunner(
        config,
        experiment_id="pilot-pool-mismatch-test",
        seed=9101,
        resume=True,
        experiment_role="pilot",
    )
    changed_payload = _spawn_pool_payload(signature=9.0)
    spawn_calls = []
    route_calls = []

    def resolve_pair(*_args):
        route_calls.append("resolved")
        return None, None, None

    _wire_fake_carla(
        monkeypatch,
        changed_payload,
        resolve_pair,
        spawn_calls,
    )
    simulator = CarlaSimulator(
        config,
        on_spawn_pair_pool=runner._persist_spawn_pair_pool,
    )

    with pytest.raises(SpawnPairPoolConsistencyError, match="before actor spawning"):
        simulator.run(_scenario(), seed=10)

    assert route_calls == []
    assert spawn_calls == []


def test_pool_mismatch_stops_runner_after_durable_failure_record(
    tmp_path,
    monkeypatch,
):
    config = _pilot_config(tmp_path, monkeypatch)
    first = ExperimentRunner(
        config,
        experiment_id="pilot-pool-fatal-test",
        seed=9101,
        experiment_role="pilot",
    )
    first._persist_spawn_pair_pool(_spawn_pool_payload())
    runner = ExperimentRunner(
        config,
        experiment_id="pilot-pool-fatal-test",
        seed=9101,
        resume=True,
        experiment_role="pilot",
    )

    class MismatchSimulator:
        calls = 0

        def run(self, _scenario, _seed):
            self.calls += 1
            runner._persist_spawn_pair_pool(
                _spawn_pool_payload(signature=9.0)
            )

    simulator = MismatchSimulator()
    runner.simulator = simulator

    with pytest.raises(SpawnPairPoolConsistencyError):
        runner.run("random", runs=5, target_completed=3)

    with runner.attempts_path.open(newline="", encoding="utf-8") as handle:
        attempts = list(csv.DictReader(handle))
    assert simulator.calls == 1
    assert len(attempts) == 1
    assert attempts[0]["failure_category"] == "spawn_pool_mismatch"
    assert attempts[0]["status"] == "simulation_failed"


class _AlwaysTimeoutClient:
    calls = []

    def __init__(self, *_args):
        pass

    def generate_json(self, _prompt, timeout_seconds=None):
        self.calls.append(timeout_seconds)
        raise OllamaRequestTimeout("simulated Ollama request timeout")


class _ForbiddenSimulator:
    def run(self, *_args):
        raise AssertionError("Generation failure must not execute CARLA")


def test_ollama_client_uses_remaining_request_timeout_without_network(
    monkeypatch,
):
    observed = {}

    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            pass

        def read(self):
            return json.dumps(
                {"response": json.dumps({"accepted": True})}
            ).encode("utf-8")

    def fake_urlopen(_request, timeout):
        observed["timeout"] = timeout
        return FakeResponse()

    monkeypatch.setattr(
        client_module.urllib.request,
        "urlopen",
        fake_urlopen,
    )
    client = OllamaClient("http://127.0.0.1:11434", "test-model", 120)

    assert client.generate_json("prompt", timeout_seconds=4.25) == {
        "accepted": True
    }
    assert observed["timeout"] == 4.25


def test_request_timeout_is_durably_recorded_as_generation_failure(
    tmp_path,
    monkeypatch,
):
    config = _pilot_config(tmp_path, monkeypatch)
    monkeypatch.setattr(runner_module, "OllamaClient", _AlwaysTimeoutClient)
    _AlwaysTimeoutClient.calls = []
    runner = ExperimentRunner(
        config,
        experiment_id="pilot-timeout-log-test",
        seed=9101,
        experiment_role="pilot",
    )
    runner.simulator = _ForbiddenSimulator()

    runner.run("llm_only", runs=1, target_completed=3)

    with runner.attempts_path.open(newline="", encoding="utf-8") as handle:
        attempt = next(csv.DictReader(handle))
    detail_path = (
        runner.root
        / "attempt_details"
        / "pilot-timeout-log-test-llm_only-0.json"
    )
    detail = json.loads(detail_path.read_text(encoding="utf-8"))

    assert len(_AlwaysTimeoutClient.calls) == 3
    assert all(timeout <= 120 for timeout in _AlwaysTimeoutClient.calls)
    assert attempt["status"] == "generation_failed"
    assert attempt["failure_category"] == "llm_request_timeout"
    assert detail["failure"]["category"] == "llm_request_timeout"
    assert len(detail["candidate_generation"]) == 3
    assert not runner.results_path.exists()
