from src.config_loader import load_config
from src.feedback.diagnosis import SafetyDiagnosis
from src.scenario.feedback_generator import choose_feedback_candidate, follows_guidance
from src.scenario.random_generator import RandomGenerator


def test_fgbm_uses_llm_candidate_when_novel_and_feedback_compliant():
    config = load_config()
    previous = RandomGenerator(config, 10).generate()
    data = previous.model_dump()
    data["scenario_id"] = "candidate"
    data["initial_distance_m"] = min(40, previous.initial_distance_m + 5)
    from src.scenario.schema import CutInScenario
    candidate = CutInScenario(**data)
    diagnosis = SafetyDiagnosis("CRITICAL", "collision", "initial_distance_m", "increase", "test")
    assert follows_guidance(candidate, previous, diagnosis)
    selected, fallback = choose_feedback_candidate(candidate, previous, diagnosis, config, False)
    assert selected.scenario_id == candidate.scenario_id
    assert fallback is False


def test_fgbm_falls_back_to_bounded_mutation_for_duplicate_candidate():
    config = load_config()
    previous = RandomGenerator(config, 12).generate()
    diagnosis = SafetyDiagnosis("NON_CRITICAL", "high_ttc", "initial_distance_m", "decrease", "test")
    selected, fallback = choose_feedback_candidate(previous, previous, diagnosis, config, True)
    assert fallback is True
    assert selected.initial_distance_m < previous.initial_distance_m
    assert config["scenario"]["bounds"]["initial_distance_m"][0] <= selected.initial_distance_m <= config["scenario"]["bounds"]["initial_distance_m"][1]
