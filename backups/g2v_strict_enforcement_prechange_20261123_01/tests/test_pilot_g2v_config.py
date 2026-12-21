from pathlib import Path

from src.config_loader import load_config, validate_experiment_seed
from scripts.run_experiment import ACTIVE_METHODS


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
    assert config["experiment"]["target_completed"] == 3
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
