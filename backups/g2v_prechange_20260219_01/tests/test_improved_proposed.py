import pytest
from unittest.mock import patch

import pandas as pd

from src.analysis.metrics import diversity, summarize
from src.config_loader import load_config
from src.feedback.diagnosis import SafetyDiagnosis
from src.feedback.memory import ScenarioMemory
from src.llm.client import LLMUnavailableError, OllamaClient
from src.scenario.feedback_generator import (
    candidate_selection_score,
    evidence_based_safety_relevance,
    select_feedback_candidate,
)
from src.scenario.random_generator import RandomGenerator
from src.scenario.schema import CutInScenario
from src.config_loader import validate_seed_groups, validate_experiment_seed


def test_variable_diversity_excludes_fixed_duration():
    config = load_config()
    frame = pd.DataFrame([
        {"ego_speed_kmh": 20, "npc_speed_kmh": 15, "initial_distance_m": 5, "cut_in_time_s": 2, "simulation_duration_s": 15},
        {"ego_speed_kmh": 60, "npc_speed_kmh": 60, "initial_distance_m": 40, "cut_in_time_s": 8, "simulation_duration_s": 15},
    ])
    assert diversity(frame, config) == pytest.approx(1.0)


def test_memory_detects_exact_and_near_duplicate(tmp_path):
    config = load_config()
    memory = ScenarioMemory(tmp_path / "memory.jsonl", config, 0.995)
    scenario = RandomGenerator(config, 10).generate()
    memory.append({"parameters": scenario.model_dump()})

    assert memory.exact_duplicate(scenario.model_dump())
    near = scenario.model_dump()
    near["ego_speed_kmh"] = scenario.ego_speed_kmh + 0.1
    assert memory.near_duplicate(near, threshold=0.005)


def test_underrepresented_region_score_prefers_empty_region(tmp_path):
    config = load_config()
    memory = ScenarioMemory(tmp_path / "memory.jsonl", config, 0.995)
    for seed in range(5):
        scenario = RandomGenerator(config, seed).generate()
        scenario.ego_speed_kmh = 20
        scenario.npc_speed_kmh = 15
        memory.append({"parameters": scenario.model_dump()})

    empty = RandomGenerator(config, 99).generate()
    empty.ego_speed_kmh = 60
    empty.npc_speed_kmh = 60
    assert memory.underrepresented_region_score(empty.model_dump()) >= 0.5


def test_candidate_selection_records_duplicate_and_fallback(tmp_path):
    config = load_config()
    memory = ScenarioMemory(tmp_path / "memory.jsonl", config, 0.995)
    previous = RandomGenerator(config, 10).generate()
    memory.append({"parameters": previous.model_dump()})
    diagnosis = SafetyDiagnosis("CRITICAL", "collision", "initial_distance_m", "increase", "test")

    decision = select_feedback_candidate(
        previous,
        previous,
        diagnosis,
        config,
        memory,
        10,
    )
    assert decision.exact_duplicate
    assert decision.fallback_used
    assert decision.reason == "bounded_mutation_fallback"
    assert 0.0 <= decision.novelty_score <= 1.0


def test_ollama_timeout_has_explicit_error():
    client = OllamaClient("http://127.0.0.1:11434", "llama3.1:8b", timeout_seconds=0.01)
    with patch("urllib.request.urlopen", side_effect=TimeoutError("slow")):
        with pytest.raises(LLMUnavailableError, match="timed out"):
            client.generate_json("test")


def test_ollama_cancellation_is_not_treated_as_response():
    client = OllamaClient("http://127.0.0.1:11434", "llama3.1:8b")
    client.cancel()
    with pytest.raises(LLMUnavailableError, match="cancelled"):
        client.generate_json("test")


def test_failed_attempts_are_not_completed_metric_rows():
    config = load_config()
    frame = pd.DataFrame([
        {
            "method": "proposed", "valid": False, "simulation_completed": False,
            "collision": False, "risk_level": "INVALID", "min_ttc_s": None,
            "min_distance_m": None, "duplicate_flag": False,
            "ego_speed_kmh": 40, "npc_speed_kmh": 30,
            "initial_distance_m": 20, "cut_in_time_s": 4,
            "simulation_duration_s": 15, "wall_clock_time_s": 0.0,
        }
    ])
    attempts = pd.DataFrame([
        {"method": "proposed", "status": "simulation_failed", "fallback_used": False},
    ])
    row = summarize(frame, config, attempts).iloc[0]
    assert row["completed_simulations"] == 0
    assert row["valid_completed_simulations"] == 0


def test_evidence_based_safety_relevance_uses_previous_verification_only(tmp_path):
    config = load_config("config/improved_proposed.yaml")
    previous = RandomGenerator(config, 10).generate()
    candidate = previous.model_copy(deep=True)
    candidate.initial_distance_m = min(40.0, previous.initial_distance_m + 5.0)
    diagnosis = SafetyDiagnosis(
        "CRITICAL",
        "collision",
        "initial_distance_m",
        "increase",
        "test",
        collision_signal=True,
        ttc_signal=True,
        distance_signal=True,
        closing_speed_signal=True,
        contributing_parameters=("initial_distance_m", "ego_speed_kmh", "npc_speed_kmh"),
    )
    verification = {
        "simulation_completed": True,
        "valid": True,
        "collision": True,
        "min_ttc_s": 0.5,
        "min_distance_m": 4.0,
        "max_closing_speed_mps": 8.0,
    }
    evidence = evidence_based_safety_relevance(candidate, previous, diagnosis, verification, config)

    assert evidence["historical_evidence_status"] == "sufficient"
    assert evidence["collision_evidence"] == 1.0
    assert evidence["ttc_evidence"] > 0.0
    assert evidence["distance_evidence"] > 0.0
    assert evidence["closing_speed_evidence"] == 1.0
    assert evidence["guided_movement"] > 0.0
    assert evidence["contributing_field_match"] == 1.0
    assert evidence["safety_relevance"] > 0.0


def test_evidence_based_safety_relevance_is_zero_without_history_or_future_outcome(tmp_path):
    config = load_config("config/improved_proposed.yaml")
    previous = RandomGenerator(config, 10).generate()
    candidate = previous.model_copy(deep=True)
    candidate.initial_distance_m = 40.0
    diagnosis = SafetyDiagnosis("CRITICAL", "collision", "initial_distance_m", "increase", "test")

    evidence = evidence_based_safety_relevance(candidate, previous, diagnosis, None, config)
    assert evidence["historical_evidence_status"] == "insufficient"
    assert evidence["safety_relevance"] == 0.0

    verification = {"simulation_completed": True, "valid": True, "collision": False,
                    "min_ttc_s": None, "min_distance_m": None, "max_closing_speed_mps": None,
                    "future_collision": True}
    insufficient = evidence_based_safety_relevance(candidate, previous, diagnosis, verification, config)
    assert insufficient["historical_evidence_status"] == "insufficient"
    assert insufficient["safety_relevance"] == 0.0


def test_holdout_seed_groups_are_disjoint_and_holdout_requires_role():
    config = load_config("config/improved_proposed.yaml")
    groups = validate_seed_groups(config)
    assert set(range(4201, 4231)) == groups["holdout"]

    validate_experiment_seed(config, 9001, "pilot")
    validate_experiment_seed(config, 8001, "development")
    validate_experiment_seed(config, 4201, "holdout")

    with pytest.raises(ValueError, match="belongs"):
        validate_experiment_seed(config, 4201, "pilot")
    with pytest.raises(ValueError, match="overlap"):
        overlapping = load_config("config/improved_proposed.yaml")
        overlapping["seed_roles"]["pilot"]["range"] = [4201, 4202]
        validate_seed_groups(overlapping)


def test_seed_group_overlap_rejected():
    config = load_config("config/improved_proposed.yaml")
    config["seed_roles"]["pilot"]["range"] = [8001, 8002]
    with pytest.raises(ValueError, match="overlap"):
        validate_seed_groups(config)
