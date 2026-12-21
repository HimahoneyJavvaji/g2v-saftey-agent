import json
from pathlib import Path

from scripts.analyze_seeded_comparison import METHODS, validate_yaml_matches_protocol
from scripts.run_experiment import ACTIVE_METHODS
from src.config_loader import load_config


ROOT = Path(__file__).resolve().parents[1]
REVIEW_DIR = ROOT / "results" / "validation" / "carla_smoke_20261123T064443Z"


def test_review_yaml_matches_the_selected_six_method_protocol():
    protocol = json.loads(
        (REVIEW_DIR / "six_method_protocol_review.json").read_text(
            encoding="utf-8"
        )
    )
    config = load_config(REVIEW_DIR / "full_experiment_config_review.yaml")

    validate_yaml_matches_protocol(config, protocol)

    assert protocol["methods"] == METHODS
    assert ACTIVE_METHODS == [
        "random",
        "search_only",
        "llm_only",
        "scenic_dsl",
        "chatscene",
        "proposed",
    ]
    assert "fgbm" not in protocol["methods"]
    assert protocol["carla"]["map"] == "Town10HD_Opt"
    assert protocol["budget"]["target_valid_completed_simulations_per_method_per_seed"] == 10
    assert protocol["budget"]["maximum_attempts_per_method_per_seed"] == 12
    assert protocol["output"]["experiment_ids"] == [
        "six_method_town10hd_seed_4101",
        "six_method_town10hd_seed_4102",
        "six_method_town10hd_seed_4103",
        "six_method_town10hd_seed_4104",
        "six_method_town10hd_seed_4105",
    ]
