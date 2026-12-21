"""Scenic-inspired structured scenario generation.

This adapter deliberately records a small, explicit DSL representation instead
of claiming compatibility with the full Scenic compiler.  The resulting
parameters still pass through the project's common CutInScenario validator.
"""
from __future__ import annotations

import json
import re
from typing import Any, Dict, Tuple
from uuid import uuid4

from .random_generator import RandomGenerator
from .schema import CutInScenario


class ScenicDslGenerator:
    """Generate a validated Scenic-inspired cut-in description."""

    def __init__(self, config: Dict[str, Any], seed: int) -> None:
        self.config = config
        self._random = RandomGenerator(config, seed)

    def generate(self) -> Tuple[CutInScenario, Dict[str, Any]]:
        scenario = self._random.generate()
        return self.from_candidate(scenario)

    def from_candidate(
        self, candidate: CutInScenario
    ) -> Tuple[CutInScenario, Dict[str, Any]]:
        dsl = self.serialize(candidate)
        scenario = self.parse(dsl)
        self._validate_config_bounds(scenario)
        return scenario, {
            "adapter": "extended_scenic_dsl_inspired",
            "representation": "scenic_inspired_dsl",
            "dsl": dsl,
            "dsl_parameters": json.loads(scenario.model_dump_json()),
            "source": "validated_candidate",
            "parser": "constrained_adapter_parser",
            "round_trip_validated": True,
            "faithfulness": "inspired_adaptation",
        }

    @staticmethod
    def serialize(scenario: CutInScenario) -> str:
        values = scenario.model_dump(exclude={"scenario_id"})
        lines = ["scenario CutInScenario"]
        for key in sorted(values):
            value = values[key]
            rendered = json.dumps(value) if isinstance(value, str) else str(value)
            lines.append("{}: {}".format(key, rendered))
        return "\n".join(lines) + "\n"

    @staticmethod
    def parse(dsl: str) -> CutInScenario:
        lines = [line.strip() for line in dsl.splitlines() if line.strip()]
        if not lines or lines[0] != "scenario CutInScenario":
            raise ValueError("Expected Scenic-inspired CutInScenario declaration")
        values: Dict[str, Any] = {}
        for line in lines[1:]:
            match = re.fullmatch(r"([a-z_]+):\s*(.+)", line)
            if match is None:
                raise ValueError("Invalid Scenic-inspired DSL statement: {}".format(line))
            key, raw_value = match.groups()
            if key in values:
                raise ValueError("Duplicate Scenic-inspired DSL field: {}".format(key))
            if key in {"scenario_type", "traffic_density", "weather"}:
                values[key] = json.loads(raw_value)
            elif key in {"ego_lane", "npc_lane"}:
                values[key] = int(raw_value)
            else:
                values[key] = float(raw_value)
        expected = {
            "scenario_type", "ego_speed_kmh", "npc_speed_kmh",
            "initial_distance_m", "ego_lane", "npc_lane", "cut_in_time_s",
            "traffic_density", "weather", "simulation_duration_s",
        }
        if set(values) != expected:
            raise ValueError(
                "Scenic-inspired DSL fields mismatch; missing={}, extra={}".format(
                    sorted(expected - set(values)), sorted(set(values) - expected)
                )
            )
        return CutInScenario(scenario_id=str(uuid4()), **values)

    def _validate_config_bounds(self, scenario: CutInScenario) -> None:
        scenario_config = self.config["scenario"]
        for field, interval in scenario_config["bounds"].items():
            value = float(getattr(scenario, field))
            low, high = (float(bound) for bound in interval)
            if not low <= value <= high:
                raise ValueError(
                    "{}={} is outside configured bounds [{}, {}]".format(
                        field, value, low, high
                    )
                )
        for field in ("traffic_density", "weather"):
            if getattr(scenario, field) not in scenario_config[field]:
                raise ValueError(
                    "{}={!r} is not configured".format(field, getattr(scenario, field))
                )
        for field in ("ego_lane", "npc_lane"):
            if getattr(scenario, field) != scenario_config[field]:
                raise ValueError(
                    "{}={} does not match configured lane {}".format(
                        field, getattr(scenario, field), scenario_config[field]
                    )
                )
