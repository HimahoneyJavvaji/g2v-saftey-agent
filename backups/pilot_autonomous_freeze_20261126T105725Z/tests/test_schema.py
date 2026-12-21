import pytest
from pydantic import ValidationError

from src.scenario.schema import CutInScenario


def test_valid_scenario() -> None:
    scenario = CutInScenario(ego_speed_kmh=40, npc_speed_kmh=35, initial_distance_m=15, cut_in_time_s=4, traffic_density="medium", weather="clear", simulation_duration_s=15)
    assert scenario.scenario_type == "cut_in"


def test_invalid_range_and_lane() -> None:
    with pytest.raises(ValidationError):
        CutInScenario(ego_speed_kmh=100, npc_speed_kmh=35, initial_distance_m=15, cut_in_time_s=4, traffic_density="medium", weather="clear", simulation_duration_s=15)
