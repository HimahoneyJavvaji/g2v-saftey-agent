from src.config_loader import load_config
from src.scenario.search_only_generator import (
    NumericSearchGenerator,
    numeric_safety_objective,
)


def _valid_verification(**overrides):
    verification = {
        "simulation_completed": True,
        "valid": True,
        "collision": False,
        "min_ttc_s": None,
        "min_cut_in_ttc_s": None,
        "min_distance_m": None,
        "max_closing_speed_mps": None,
    }
    verification.update(overrides)
    return verification


def test_search_objective_uses_numeric_verification_not_semantic_fields():
    config = load_config()
    numeric = _valid_verification(
        min_cut_in_ttc_s=0.5,
        semantic_diagnosis={"safety_class": "CRITICAL"},
        mutation_guidance={"direction": "increase"},
    )
    semantic_only = _valid_verification(
        semantic_diagnosis={"safety_class": "CRITICAL"},
        mutation_guidance={"direction": "increase"},
    )

    assert numeric_safety_objective(numeric, config) > 0.0
    assert numeric_safety_objective(semantic_only, config) == 0.0


def test_search_objective_ignores_invalid_simulation_measurements():
    config = load_config()

    score = numeric_safety_objective(
        _valid_verification(
            simulation_completed=False,
            collision=True,
            min_ttc_s=0.1,
        ),
        config,
    )

    assert score == 0.0


def test_search_generator_reproducibly_selects_bounded_numeric_coordinates():
    config = load_config()
    initial_a = NumericSearchGenerator(config, seed=22)
    initial_b = NumericSearchGenerator(config, seed=22)
    first_a, metadata_a = initial_a.generate(None, None, 0)
    first_b, _ = initial_b.generate(None, None, 0)
    verification = _valid_verification(min_ttc_s=1.5)

    next_a, next_metadata = initial_a.generate(first_a, verification, 1)
    next_b, _ = initial_b.generate(first_b, verification, 1)

    assert first_a.model_dump(exclude={"scenario_id"}) == first_b.model_dump(
        exclude={"scenario_id"}
    )
    assert metadata_a["strategy"] == "seeded_random_initialization"
    assert next_a.model_dump(exclude={"scenario_id"}) == next_b.model_dump(
        exclude={"scenario_id"}
    )
    assert next_metadata["strategy"] == "bounded_coordinate_search"
    assert next_metadata["numeric_objective"] > 0.0
    assert next_a.scenario_id != first_a.scenario_id
