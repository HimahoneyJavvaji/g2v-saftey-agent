from src.feedback.diagnosis import SafetyDiagnosis
from src.config_loader import load_config
from src.scenario.mutation import mutate_scenario
from src.scenario.random_generator import RandomGenerator


def test_safe_mutation_reduces_distance() -> None:
    config = load_config(); scenario = RandomGenerator(config, 1).generate(); diagnosis = SafetyDiagnosis("NON_CRITICAL", "high_ttc", "initial_distance_m", "decrease", "test")
    mutated = mutate_scenario(scenario, diagnosis, config)
    assert mutated.initial_distance_m <= scenario.initial_distance_m


def test_mutation_is_reproducible_and_changes_recommended_dimension() -> None:
    config = load_config(); scenario = RandomGenerator(config, 1).generate(); diagnosis = SafetyDiagnosis("NEAR_CRITICAL", "low_ttc", "npc_speed_kmh", "increase", "test")
    first = mutate_scenario(scenario, diagnosis, config)
    second = mutate_scenario(scenario, diagnosis, config)
    assert first.model_dump(exclude={"scenario_id"}) == second.model_dump(exclude={"scenario_id"})
    assert first.npc_speed_kmh != scenario.npc_speed_kmh


def test_mutation_stays_within_all_configured_bounds() -> None:
    config = load_config(); scenario = RandomGenerator(config, 1).generate()
    diagnoses = [
        SafetyDiagnosis("CRITICAL", "collision", "initial_distance_m", "increase", "test"),
        SafetyDiagnosis("INVALID", "invalid_execution", "simulation_duration_s", "increase", "test"),
    ]
    for diagnosis in diagnoses:
        mutated = mutate_scenario(scenario, diagnosis, config)
        for field, bounds in config["scenario"]["bounds"].items():
            value = getattr(mutated, field)
            assert bounds[0] <= value <= bounds[1]


def test_verification_to_diagnosis_to_mutation() -> None:
    config = load_config()
    scenario = RandomGenerator(config, 1).generate()
    from src.feedback.diagnosis import diagnose
    from src.verification.safety_verifier import verify_samples

    verification = verify_samples(
        [{"timestamp_s": 1.0, "distance_m": 4.0, "ttc_s": 0.5, "lane_deviation_m": 0.1}],
        collision=False,
        completed=True,
        thresholds=config["safety"],
    )
    diagnosis = diagnose(verification, config)
    first = mutate_scenario(scenario, diagnosis, config)
    second = mutate_scenario(scenario, diagnosis, config)
    target = diagnosis.recommended_mutation_dimension
    assert diagnosis.safety_class == "CRITICAL"
    assert target
    assert getattr(first, target) != getattr(scenario, target)
    low, high = config["scenario"]["bounds"][target]
    assert low <= getattr(first, target) <= high
    assert first.model_dump(exclude={"scenario_id"}) == second.model_dump(exclude={"scenario_id"})
