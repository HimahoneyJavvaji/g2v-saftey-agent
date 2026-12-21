from src.carla_sim.world import map_names_match


def test_map_names_match_short_and_carla_names() -> None:
    assert map_names_match("Carla/Maps/Town01", "Town01")
    assert map_names_match("Carla\\Maps\\Town01", "Town01")
    assert not map_names_match("Carla/Maps/Town02", "Town01")