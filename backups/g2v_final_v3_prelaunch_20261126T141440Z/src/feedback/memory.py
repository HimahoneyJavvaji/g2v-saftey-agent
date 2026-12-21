"""JSONL scenario memory and normalized parameter-space similarity."""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

NUMERIC = ("ego_speed_kmh", "npc_speed_kmh", "initial_distance_m", "cut_in_time_s")
# Weather and traffic_density are currently descriptive metadata only; they are
# deliberately excluded until the simulator applies them as experimental factors.
CATEGORICAL: Tuple[str, ...] = ()


def scenario_vector(scenario: Dict[str, Any], config: Dict[str, Any]) -> List[float]:
    bounds = config["scenario"]["bounds"]

    vector = []

    for key in NUMERIC:
        if key not in scenario:
            continue

        low = float(bounds[key][0])
        high = float(bounds[key][1])

        if high == low:
            vector.append(0.0)
        else:
            vector.append(
                (float(scenario[key]) - low) / (high - low)
            )

    for key in CATEGORICAL:
        if key not in scenario:
            continue

        choices = config["scenario"][key]

        vector.extend(
            1.0 if scenario[key] == choice else 0.0
            for choice in choices
        )

    return vector


VARIABLE_NUMERIC = (
    "ego_speed_kmh",
    "npc_speed_kmh",
    "initial_distance_m",
    "cut_in_time_s",
)


def variable_scenario_vector(scenario: Dict[str, Any], config: Dict[str, Any]) -> List[float]:
    """Normalize only parameters that vary in the experiment."""
    bounds = config["scenario"]["bounds"]
    missing = [key for key in VARIABLE_NUMERIC if key not in scenario]
    if missing:
        raise ValueError(
            "Scenario is missing variable parameters: {}".format(
                ", ".join(missing)
            )
        )
    vector = []
    for key in VARIABLE_NUMERIC:
        low = float(bounds[key][0])
        high = float(bounds[key][1])
        vector.append(0.0 if high == low else (float(scenario[key]) - low) / (high - low))
    return vector


def variable_normalized_distance(first: Dict[str, Any], second: Dict[str, Any], config: Dict[str, Any]) -> float:
    a = variable_scenario_vector(first, config)
    b = variable_scenario_vector(second, config)
    return sum(abs(x - y) for x, y in zip(a, b)) / len(a)

def normalized_distance(first: Dict[str, Any], second: Dict[str, Any], config: Dict[str, Any]) -> float:
    return variable_normalized_distance(first, second, config)


class ScenarioMemory:
    def __init__(self, path: Union[str, Path], config: Dict[str, Any], threshold: float) -> None:
        self.path, self.config, self.threshold = Path(path), config, threshold
        self.records: List[Dict[str, Any]] = []
        if self.path.exists():
            with self.path.open(encoding="utf-8") as handle:
                self.records = [json.loads(line) for line in handle if line.strip()]

    def is_duplicate(self, scenario: Dict[str, Any], recent_only: Optional[int] = None) -> bool:
        records = self.records[-recent_only:] if recent_only else self.records
        return any(normalized_distance(scenario, record["parameters"], self.config) <= 1.0 - self.threshold for record in records)

    def exact_duplicate(self, scenario: Dict[str, Any], recent_only: Optional[int] = None) -> bool:
        vector = variable_scenario_vector(scenario, self.config)
        records = self.records[-recent_only:] if recent_only else self.records
        return any(variable_scenario_vector(record["parameters"], self.config) == vector for record in records)

    def near_duplicate(self, scenario: Dict[str, Any], threshold: Optional[float] = None, recent_only: Optional[int] = None) -> bool:
        """Detect exact or near duplicates using normalized variable-parameter L1 distance."""
        distance_limit = float(threshold if threshold is not None else max(0.0, 1.0 - self.threshold))
        records = self.records[-recent_only:] if recent_only else self.records
        return any(variable_normalized_distance(scenario, record["parameters"], self.config) <= distance_limit for record in records)

    def novelty_score(self, scenario: Dict[str, Any], recent_only: Optional[int] = None) -> float:
        """Return nearest-archive normalized distance: 1 is maximally novel."""
        records = self.records[-recent_only:] if recent_only else self.records
        variable_scenario_vector(scenario, self.config)
        if not records:
            return 1.0
        distances = [
            variable_normalized_distance(scenario, record["parameters"], self.config)
            for record in records
        ]
        return max(0.0, min(1.0, min(distances)))

    def underrepresented_region_score(self, scenario: Dict[str, Any], bins: int = 4) -> float:
        """Favor grid regions visited less often than the rest of the accepted history."""
        vector = variable_scenario_vector(scenario, self.config)
        if not self.records:
            return 1.0
        if not vector:
            return 0.0
        region = tuple(min(bins - 1, int(value * bins)) for value in vector)
        counts: Dict[Tuple[int, ...], int] = {}
        for record in self.records:
            recorded_vector = variable_scenario_vector(record["parameters"], self.config)
            recorded_region = tuple(min(bins - 1, int(value * bins)) for value in recorded_vector)
            counts[recorded_region] = counts.get(recorded_region, 0) + 1
        maximum = max(counts.values())
        return 1.0 - (counts.get(region, 0) / maximum)

    def append(self, record: Dict[str, Any]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, default=str, allow_nan=False) + "\n")
            handle.flush()
            os.fsync(handle.fileno())
        self.records.append(record)

    def archive_attempt(
        self,
        scenario: Dict[str, Any],
        method: str,
        run_id: str,
        attempt_status: str,
        verification: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Archive a selected attempted configuration without faking a result."""
        record: Dict[str, Any] = {
            "scenario_id": scenario["scenario_id"],
            "method": method,
            "run_id": run_id,
            "attempt_status": attempt_status,
            "parameters": scenario,
        }
        if verification is not None:
            record.update(verification)
        self.append(record)
