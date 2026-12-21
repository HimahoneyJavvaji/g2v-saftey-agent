import copy

import pytest

from src.scenario import llm_generator as llm_generator_module
from src.scenario.llm_generator import GenerationDeadlineExceeded
from src.config_loader import load_config
from src.experiments.runner import _annotate_candidate_trace
from src.scenario.llm_generator import LLMGenerator


class SequenceClient:
    def __init__(self, responses):
        self.responses = list(responses)

    def generate_json(self, prompt, timeout_seconds=None):
        return self.responses.pop(0)


class DeadlineClock:
    def __init__(self):
        self.value = 0.0

    def monotonic(self):
        return self.value


class DeadlineTimeoutClient:
    def __init__(self, clock):
        self.clock = clock
        self.timeouts = []

    def generate_json(self, prompt, timeout_seconds=None):
        self.timeouts.append(timeout_seconds)
        self.clock.value += timeout_seconds
        raise TimeoutError("simulated request timeout")


def scenario_data(scenario_id="cut_in_001", ego_speed=40):
    return {
        "scenario_id": scenario_id,
        "scenario_type": "cut_in",
        "ego_speed_kmh": ego_speed,
        "npc_speed_kmh": 30,
        "initial_distance_m": 20,
        "ego_lane": 1,
        "npc_lane": 2,
        "cut_in_time_s": 4,
        "traffic_density": "low",
        "weather": "clear",
        "simulation_duration_s": 15,
    }


def test_llm_scenario_ids_are_canonical_and_unique():
    generator = LLMGenerator(
        SequenceClient([scenario_data(), scenario_data()]), load_config()
    )

    first = generator.generate()
    second = generator.generate()

    assert first.scenario_id != second.scenario_id
    assert generator.last_attempt_count == 1
    assert generator.last_retry_count == 0


def test_llm_generator_tracks_invalid_candidate_retry():
    generator = LLMGenerator(
        SequenceClient([scenario_data(ego_speed=100), scenario_data()]),
        load_config(),
    )

    scenario = generator.generate()

    assert scenario.ego_speed_kmh == 40
    assert generator.last_attempt_count == 2
    assert generator.last_retry_count == 1


def test_llm_generator_enforces_frozen_config_bounds():
    config = copy.deepcopy(load_config())
    config["scenario"]["bounds"]["ego_speed_kmh"] = [30, 45]
    generator = LLMGenerator(
        SequenceClient([
            scenario_data(ego_speed=50),
            scenario_data(ego_speed=40),
        ]),
        config,
    )

    scenario = generator.generate()

    assert scenario.ego_speed_kmh == 40
    assert generator.last_retry_count == 1


def test_candidate_batch_persists_each_rejection_and_valid_candidate():
    config = copy.deepcopy(load_config())
    config["improved_proposed"] = {"candidate_generation_limit": 3}
    generator = LLMGenerator(
        SequenceClient([
            scenario_data(ego_speed=100),
            scenario_data(),
            scenario_data(),
        ]),
        config,
    )
    trace_updates = []

    candidates, trace = generator.generate_candidates(
        on_trace_update=lambda current: trace_updates.append(current),
    )

    assert len(candidates) == 2
    assert [row["status"] for row in trace] == [
        "rejected",
        "validated",
        "validated",
    ]
    assert len({candidate.scenario_id for candidate in candidates}) == 2
    assert len(trace_updates) == 6
    assert trace_updates[0][0]["status"] == "in_progress"
    assert trace_updates[1][0]["status"] == "rejected"
    assert trace[0]["raw_candidate_data"]["ego_speed_kmh"] == 100
    annotated = _annotate_candidate_trace("llm_only", 0, trace)
    assert annotated[0]["scenario_parameters"]["ego_speed_kmh"] == 100
    assert annotated[0]["predicted_gap_at_cut_in_m"] < 2.0
    assert annotated[0]["rejection_reason"]


def test_llm_retries_stop_at_total_generation_deadline(monkeypatch):
    clock = DeadlineClock()
    monkeypatch.setattr(llm_generator_module.time, "monotonic", clock.monotonic)
    config = copy.deepcopy(load_config())
    config["ollama"]["timeout_seconds"] = 120
    config["ollama"]["max_retries"] = 2
    config["improved_proposed"] = {"candidate_generation_limit": 3}
    client = DeadlineTimeoutClient(clock)
    generator = LLMGenerator(client, config)
    generator.generation_deadline_seconds = 2.5

    with pytest.raises(GenerationDeadlineExceeded):
        generator.generate()

    assert client.timeouts == [2.5]
    assert generator.last_attempt_count == 1
    assert generator.generation_trace[-1]["status"] == "generation_deadline_exceeded"


def test_g2v_candidate_retries_stop_at_total_generation_deadline(monkeypatch):
    clock = DeadlineClock()
    monkeypatch.setattr(llm_generator_module.time, "monotonic", clock.monotonic)
    config = copy.deepcopy(load_config())
    config["ollama"]["timeout_seconds"] = 120
    config["ollama"]["max_retries"] = 2
    config["improved_proposed"] = {
        "candidate_generation_limit": 3,
        "per_attempt_generation_timeout_s": 60,
    }
    client = DeadlineTimeoutClient(clock)
    generator = LLMGenerator(client, config)
    generator.generation_deadline_seconds = 1.5

    with pytest.raises(GenerationDeadlineExceeded):
        generator.generate_candidates()

    assert client.timeouts == [1.5]
    assert generator.last_attempt_count == 1
    assert generator.generation_trace[-1]["status"] == "generation_deadline_exceeded"