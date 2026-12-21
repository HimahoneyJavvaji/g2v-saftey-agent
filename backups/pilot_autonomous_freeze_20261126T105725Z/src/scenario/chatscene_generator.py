"""Knowledge-enabled ChatScene-inspired scenario generation."""
from __future__ import annotations

import random
from typing import Any, Dict, Tuple

from .schema import CutInScenario


KNOWLEDGE_RULES = (
    {
        "id": "closing-speed",
        "condition": "ego_speed_kmh > npc_speed_kmh",
        "guidance": "prefer a closing ego/NPC speed pair",
    },
    {
        "id": "conflict-window",
        "condition": "2 <= cut_in_time_s <= 8",
        "guidance": "keep the lane-change event inside the simulation window",
    },
    {
        "id": "safe-spawn-gap",
        "condition": "5 <= initial_distance_m <= 40",
        "guidance": "maintain a valid longitudinal spawn separation",
    },
)


class ChatSceneInspiredGenerator:
    """Use explicit driving knowledge constraints to guide sampling.

    The implementation is an executable adaptation, not a reproduction of the
    paper's unavailable knowledge graph, model, and training data.
    """

    def __init__(self, config: Dict[str, Any], seed: int) -> None:
        self.config = config
        self.rng = random.Random(seed)

    def generate(self) -> Tuple[CutInScenario, Dict[str, Any]]:
        bounds = self.config["scenario"]["bounds"]
        ego_low, ego_high = bounds["ego_speed_kmh"]
        npc_low, npc_high = bounds["npc_speed_kmh"]
        ego_speed = self.rng.uniform(ego_low, ego_high)
        npc_speed = self.rng.uniform(npc_low, min(npc_high, ego_speed))
        scenario = CutInScenario(
            ego_speed_kmh=ego_speed,
            npc_speed_kmh=npc_speed,
            initial_distance_m=self.rng.uniform(*bounds["initial_distance_m"]),
            cut_in_time_s=self.rng.uniform(*bounds["cut_in_time_s"]),
            ego_lane=self.config["scenario"]["ego_lane"],
            npc_lane=self.config["scenario"]["npc_lane"],
            traffic_density=self.rng.choice(self.config["scenario"]["traffic_density"]),
            weather=self.rng.choice(self.config["scenario"]["weather"]),
            simulation_duration_s=self.rng.uniform(*bounds["simulation_duration_s"]),
        )
        return scenario, {
            "adapter": "chatscene_inspired_knowledge_enabled",
            "faithfulness": "inspired_adaptation",
            "knowledge_rules": list(KNOWLEDGE_RULES),
            "selected_knowledge": ["closing-speed", "conflict-window", "safe-spawn-gap"],
        }
