import pytest

from src.config_loader import load_config
from src.llm.prompts import scenario_prompt
from src.scenario.chatscene_generator import ChatSceneInspiredGenerator
from src.scenario.random_generator import RandomGenerator
from src.scenario.scenic_dsl_generator import ScenicDslGenerator


@pytest.fixture
def config():
    return load_config("config/config.yaml")


def test_scenic_adapter_returns_valid_scenario_and_dsl_metadata(config):
    scenario, metadata = ScenicDslGenerator(config, seed=4101).generate()

    assert scenario.scenario_type == "cut_in"
    assert metadata["adapter"] == "extended_scenic_dsl_inspired"
    assert "scenario CutInScenario" in metadata["dsl"]
    assert metadata["dsl_parameters"]["scenario_id"] == scenario.scenario_id
    assert metadata["round_trip_validated"] is True


def test_chatscene_adapter_records_knowledge_used(config):
    scenario, metadata = ChatSceneInspiredGenerator(config, seed=4101).generate()

    assert scenario.ego_speed_kmh >= scenario.npc_speed_kmh
    assert metadata["adapter"] == "chatscene_inspired_knowledge_enabled"
    assert metadata["selected_knowledge"] == [
        "closing-speed",
        "conflict-window",
        "safe-spawn-gap",
    ]


def test_scenario_prompt_keeps_measured_feedback_and_compacts_trace_history(config):
    prompt = scenario_prompt(
        config,
        previous={"ego_speed_kmh": 45.0},
        verification={
            "simulation_completed": True,
            "collision": True,
            "min_ttc_s": 0.7,
            "collision_events": [{"raw_sensor_payload": "large"}],
        },
        diagnosis={"mutation_guidance": {"dimension": "initial_distance_m"}},
        history=[
            {
                "parameters": {"ego_speed_kmh": 45.0},
                "collision": True,
                "min_ttc_s": 0.7,
                "collision_events": [{"raw_sensor_payload": "large"}],
            }
        ],
    )

    assert '"collision": true' in prompt
    assert '"min_ttc_s": 0.7' in prompt
    assert "collision_events" not in prompt
    assert "raw_sensor_payload" not in prompt


def test_seeded_non_llm_generators_reproduce_parameters(config):
    random_a = RandomGenerator(config, seed=4101).generate()
    random_b = RandomGenerator(config, seed=4101).generate()
    knowledge_a, _ = ChatSceneInspiredGenerator(config, seed=4101).generate()
    knowledge_b, _ = ChatSceneInspiredGenerator(config, seed=4101).generate()

    assert random_a.model_dump(exclude={"scenario_id"}) == random_b.model_dump(
        exclude={"scenario_id"}
    )
    assert knowledge_a.model_dump(exclude={"scenario_id"}) == knowledge_b.model_dump(
        exclude={"scenario_id"}
    )
