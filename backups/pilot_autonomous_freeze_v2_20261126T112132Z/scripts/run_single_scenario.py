from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.carla_sim.simulator import CarlaSimulator
from src.config_loader import load_config
from src.scenario.validator import validate_scenario
from src.verification.safety_verifier import verify_samples


DEFAULT = {
    "scenario_id": "single-test",
    "scenario_type": "cut_in",
    "ego_speed_kmh": 40,
    "npc_speed_kmh": 35,
    "initial_distance_m": 15,
    "ego_lane": 1,
    "npc_lane": 2,
    "cut_in_time_s": 4,
    "traffic_density": "medium",
    "weather": "clear",
    "simulation_duration_s": 15,
}


def _json_safe(value: Any) -> Any:
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, dict):
        return {key: _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    return value


def _write_detailed_result(path: Path, document: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    serialized = json.dumps(_json_safe(document), indent=2, allow_nan=False)
    with path.open("x", encoding="utf-8") as handle:
        handle.write(serialized)
        handle.write("\n")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--scenario-json")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--output-json", type=Path)
    args = parser.parse_args()

    payload = (
        json.loads(Path(args.scenario_json).read_text(encoding="utf-8"))
        if args.scenario_json
        else DEFAULT
    )
    config = load_config()
    scenario = validate_scenario(payload)
    raw = CarlaSimulator(config).run(scenario, args.seed)
    verification = verify_samples(
        raw["samples"],
        raw["collision"],
        raw["completed"],
        config["safety"],
        collision_timestamp_s=raw.get("collision_timestamp_s"),
        collision_timestamp_raw_s=raw.get("collision_timestamp_raw_s"),
        simulation_start_timestamp_s=raw.get(
            "simulation_start_timestamp_s"
        ),
        collision_events=raw.get("collision_events"),
    )
    result = {
        "scenario_id": scenario.scenario_id,
        "valid": verification.valid,
        "collision": verification.collision,
        "min_ttc_s": verification.min_ttc_s,
        "min_distance_m": verification.min_distance_m,
        "lane_deviation_m": verification.max_lane_deviation_m,
        "simulation_duration_s": scenario.simulation_duration_s,
    }

    if args.output_json is not None:
        detailed_result = {
            "scenario_id": scenario.scenario_id,
            "seed": args.seed,
            "scenario_configuration": scenario.model_dump(mode="json"),
            "effective_configuration": config,
            "valid": verification.valid,
            "collision": verification.collision,
            "simulation": raw,
            "verification": verification.as_dict(),
        }
        _write_detailed_result(args.output_json, detailed_result)

    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
