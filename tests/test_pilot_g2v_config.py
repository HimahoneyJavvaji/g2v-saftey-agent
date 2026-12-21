import copy
from pathlib import Path
import sys

import pytest

from src.config_loader import (
    load_config,
    validate_attempt_ceiling,
    validate_experiment_seed,
)
from scripts.run_experiment import ACTIVE_METHODS
from scripts import run_experiment


def test_pilot_configuration_is_isolated_and_matches_six_method_protocol():
    config_path = Path(__file__).resolve().parents[1] / "config" / "pilot_g2v_improved.yaml"
    config = load_config(config_path)

    assert config["carla"]["town"] == "Town10HD_Opt"
    assert config["carla"]["fixed_delta_seconds"] == 0.05
    assert config["ollama"]["model"] == "llama3.1:8b"
    assert config["experiment"]["methods"] == ACTIVE_METHODS
    assert "fgbm" not in config["experiment"]["methods"]
    assert config["scenario"]["bounds"] == {
        "ego_speed_kmh": [20, 60],
        "npc_speed_kmh": [15, 60],
        "initial_distance_m": [5, 40],
        "cut_in_time_s": [2, 8],
        "simulation_duration_s": [15, 15],
    }
    assert config["experiment"]["default_runs"] == 5
    assert config["experiment"]["max_attempts_per_method_seed"] == 5
    assert config["experiment"]["target_completed"] == 3
    assert config["ollama"]["generation_deadline_seconds_by_method"] == {
        "llm_only": 360,
        "scenic_dsl": 360,
    }
    assert config["ollama"]["timeout_seconds"] == 120
    assert config["ollama"]["max_retries"] == 2
    assert config["improved_proposed"]["candidate_generation_limit"] == 3
    assert config["improved_proposed"]["per_attempt_generation_timeout_s"] == 60
    assert config["improved_proposed"]["selection_weights"] == {
        "novelty": 0.45,
        "underrepresented": 0.25,
        "guidance": 0.20,
        "safety_relevance": 0.10,
        "validity": 0.05,
    }
    assert config["safety"] == {
        "critical_ttc_threshold_s": 1.0,
        "near_critical_ttc_threshold_s": 2.0,
        "small_distance_threshold_m": 8.0,
        "ttc_lateral_corridor_m": 2.5,
        "similarity_threshold": 0.995,
        "high_closing_speed_threshold_mps": 5.0,
    }

    for seed in (9101, 9102, 9103):
        validate_experiment_seed(config, seed, "pilot")

    assert 6 * 3 * config["experiment"]["target_completed"] == 54
    assert 6 * 3 * config["experiment"]["default_runs"] == 90


def test_pilot_configuration_rejects_default_attempts_above_ceiling():
    config = copy.deepcopy(
        load_config(
            Path(__file__).resolve().parents[1]
            / "config"
            / "pilot_g2v_improved.yaml"
        )
    )
    config["experiment"]["default_runs"] = 6

    with pytest.raises(ValueError, match="attempt ceiling"):
        validate_attempt_ceiling(config)


def test_cli_rejects_pilot_run_override_above_ceiling(monkeypatch):
    config_path = (
        Path(__file__).resolve().parents[1]
        / "config"
        / "pilot_g2v_improved.yaml"
    )
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "run_experiment.py",
            "--method",
            "all",
            "--runs",
            "6",
            "--config",
            str(config_path),
        ],
    )

    with pytest.raises(SystemExit) as error:
        run_experiment.main()

    assert error.value.code == 2


def test_final_v3_seed_role_is_separate_and_exact():
    config = load_config(
        Path(__file__).resolve().parents[1]
        / "config"
        / "pilot_g2v_spawn_pool_v2.yaml"
    )

    final_range = config["seed_roles"]["final_v3"]["range"]
    assert set(range(4301, 4331)) == set(
        range(final_range[0], final_range[1] + 1)
    )

    assert set(range(8001, 8011)).isdisjoint(
        set(range(4301, 4331))
    )
    assert set(range(9111, 9118)).isdisjoint(
        set(range(4301, 4331))
    )
    assert set(range(4201, 4231)).isdisjoint(
        set(range(4301, 4331))
    )

    for seed in range(4301, 4331):
        validate_experiment_seed(config, seed, "final_v3")


@pytest.mark.parametrize("seed", [4300, 4331, 4201, 9115, 8001])
def test_final_v3_rejects_seeds_outside_exact_range(seed):
    config = load_config(
        Path(__file__).resolve().parents[1]
        / "config"
        / "pilot_g2v_spawn_pool_v2.yaml"
    )

    with pytest.raises(ValueError):
        validate_experiment_seed(config, seed, "final_v3")


def test_existing_seed_roles_remain_unchanged_with_final_v3_added():
    config = load_config(
        Path(__file__).resolve().parents[1]
        / "config"
        / "pilot_g2v_spawn_pool_v2.yaml"
    )

    assert set(range(8001, 8011)) == set(
        range(
            config["seed_roles"]["development"]["range"][0],
            config["seed_roles"]["development"]["range"][1] + 1,
        )
    )
    assert set(range(9111, 9118)) == set(
        range(
            config["seed_roles"]["pilot"]["range"][0],
            config["seed_roles"]["pilot"]["range"][1] + 1,
        )
    )
    assert set(range(4201, 4231)) == set(
        range(
            config["seed_roles"]["holdout"]["range"][0],
            config["seed_roles"]["holdout"]["range"][1] + 1,
        )
    )
    for seed in (8001, 9115, 4201):
        role = (
            "development"
            if seed == 8001
            else "pilot"
            if seed == 9115
            else "holdout"
        )
        validate_experiment_seed(config, seed, role)
