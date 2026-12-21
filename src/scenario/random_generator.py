"""Reproducible random baseline generator."""
from __future__ import annotations

import random
from typing import Any, Dict

from .schema import CutInScenario


class RandomGenerator:
    def __init__(self, config: Dict[str, Any], seed: int) -> None:
        self.config = config
        self.rng = random.Random(seed)

    def generate(self) -> CutInScenario:
        bounds = self.config["scenario"]["bounds"]
        value = lambda key: self.rng.uniform(*bounds[key])
        return CutInScenario(
            ego_speed_kmh=value("ego_speed_kmh"),
            npc_speed_kmh=value("npc_speed_kmh"),
            initial_distance_m=value("initial_distance_m"),
            cut_in_time_s=value("cut_in_time_s"),
            ego_lane=self.config["scenario"]["ego_lane"],
            npc_lane=self.config["scenario"]["npc_lane"],
            traffic_density=self.rng.choice(self.config["scenario"]["traffic_density"]),
            weather=self.rng.choice(self.config["scenario"]["weather"]),
            simulation_duration_s=value("simulation_duration_s"),
        )
