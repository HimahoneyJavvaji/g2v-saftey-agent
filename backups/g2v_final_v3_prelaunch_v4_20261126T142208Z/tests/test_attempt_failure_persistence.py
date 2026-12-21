import csv
import hashlib
import json
import shutil
from pathlib import Path

import pytest

from src.config_loader import load_config
from src.carla_sim.vehicles import SpawnPairValidationError
from src.experiments.runner import ExperimentRunner


def _pool_metadata(pool_id_salt):
    fingerprint = {
        "map_name": "Town05_Opt",
        "maximum_initial_distance_m": 40.0,
        "maximum_route_length_m": 173.0,
        "pairs": [{"pair_id": "pair-1", "signature": [pool_id_salt]}],
    }
    return {
        "map_name": "Town05_Opt",
        "pool_id": hashlib.sha256(
            json.dumps(fingerprint, sort_keys=True).encode("utf-8")
        ).hexdigest()[:16],
        "pair_count": 4,
        "fingerprint": fingerprint,
    }


class SpawnFailureSimulator:
    def run(self, _scenario, _seed):
        raise SpawnPairValidationError(
            "scenario_spawn_pair_infeasible",
            "Adjacent route ends before the maneuver",
            {
                "spawn_pair_id": "pair-1",
                "spawn_pair_pool": _pool_metadata(1.0),
            },
        )


def test_spawn_pair_failure_is_logged_without_creating_a_result_row(
    tmp_path,
    monkeypatch,
):
    config_path = Path(__file__).resolve().parents[1] / "config" / "config.yaml"
    config = load_config(config_path)
    (tmp_path / "config").mkdir()
    shutil.copy2(config_path, tmp_path / "config" / "config.yaml")
    monkeypatch.chdir(tmp_path)

    runner = ExperimentRunner(
        config,
        experiment_id="spawn-failure-test",
        seed=17,
    )
    runner.simulator = SpawnFailureSimulator()
    runner.run("random", runs=1)

    raw_root = tmp_path / "results" / "raw" / "spawn-failure-test"
    with (raw_root / "attempts.csv").open(newline="", encoding="utf-8") as handle:
        attempt = next(csv.DictReader(handle))
    detail = json.loads(
        (raw_root / "attempt_details" / "spawn-failure-test-random-0.json")
        .read_text(encoding="utf-8")
    )
    pool = json.loads(
        (raw_root / "spawn_pair_pool.json").read_text(encoding="utf-8")
    )

    assert attempt["status"] == "simulation_failed"
    assert attempt["failure_category"] == "scenario_spawn_pair_infeasible"
    assert detail["spawn_pair_id"] == "pair-1"
    assert "Traceback (most recent call last)" in detail["failure"]["traceback"]
    assert "SpawnPairValidationError" in detail["failure"]["traceback"]
    initial_pool = _pool_metadata(1.0)
    assert detail["spawn_pair_pool"]["pool_id"] == initial_pool["pool_id"]
    assert pool["pools"]["Town05_Opt"]["pool_id"] == initial_pool["pool_id"]
    assert not (raw_root / "results.csv").exists()
    changed_pool = _pool_metadata(2.0)
    with pytest.raises(ValueError, match="pool changed"):
        runner._persist_spawn_pair_pool(changed_pool)
