import copy

from src.config_loader import load_config
from src.scenario.llm_generator import LLMGenerator


class SequenceClient:
    def __init__(self, responses):
        self.responses = list(responses)

    def generate_json(self, prompt):
        return self.responses.pop(0)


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