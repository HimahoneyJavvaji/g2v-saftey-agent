import pytest
from src.scenario.validator import validate_scenario


def test_extra_keys_rejected() -> None:
    with pytest.raises(Exception):
        validate_scenario({"ego_speed_kmh": 40, "npc_speed_kmh": 35, "initial_distance_m": 15, "cut_in_time_s": 4, "traffic_density": "medium", "weather": "clear", "simulation_duration_s": 15, "unexpected": 1})
