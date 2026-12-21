"""Run isolated CARLA smoke validations for the active six-method registry."""
from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

import yaml

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from src.carla_sim.connection import connect
from src.config_loader import load_config
from src.experiments import runner as runner_module
from src.experiments.runner import ExperimentRunner
from src.llm.client import OllamaClient

METHODS = [
    "random",
    "search_only",
    "llm_only",
    "scenic_dsl",
    "chatscene",
    "proposed",
]
_LLM_REQUEST_INDEX = 0
_LLM_OUTPUT_DIR: Path


class CapturingOllamaClient:
    """Keep actual prompts and parsed Ollama responses in the validation output."""

    def __init__(self, host: str, model: str, timeout_seconds: float) -> None:
        self.client = OllamaClient(host, model, timeout_seconds)

    def cancel(self) -> None:
        self.client.cancel()

    def generate_json(self, prompt: str) -> Any:
        global _LLM_REQUEST_INDEX
        _LLM_REQUEST_INDEX += 1
        path = _LLM_OUTPUT_DIR / "llm_requests" / (
            "request_{:03d}.json".format(_LLM_REQUEST_INDEX)
        )
        path.parent.mkdir(parents=True, exist_ok=True)
        payload: Dict[str, Any] = {
            "request_index": _LLM_REQUEST_INDEX,
            "prompt": prompt,
            "prompt_characters": len(prompt),
        }
        try:
            response = self.client.generate_json(prompt)
            payload["parsed_response"] = response
            return response
        except Exception as exc:
            payload["error"] = repr(exc)
            raise
        finally:
            path.write_text(
                json.dumps(payload, indent=2, default=str, allow_nan=False),
                encoding="utf-8",
            )


def _read_rows(path: Path) -> List[Dict[str, str]]:
    import csv

    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, default=4101)
    parser.add_argument("--output-dir", default=None)
    args = parser.parse_args()

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    output = Path(args.output_dir) if args.output_dir else (
        PROJECT_ROOT / "results" / "validation" / ("carla_smoke_" + timestamp)
    )
    output = output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    global _LLM_OUTPUT_DIR
    _LLM_OUTPUT_DIR = output

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
        handlers=[
            logging.FileHandler(output / "validation.log", encoding="utf-8"),
            logging.StreamHandler(sys.stdout),
        ],
    )
    logger = logging.getLogger("carla_smoke_validation")

    config = load_config(PROJECT_ROOT / "config" / "config.yaml")
    client = connect(config)
    world = client.get_world()
    carla_map = world.get_map().name
    config["carla"]["town"] = carla_map.rsplit("/", 1)[-1]
    env = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "client_version": client.get_client_version(),
        "server_version": client.get_server_version(),
        "active_map": carla_map,
        "spawn_point_count": len(world.get_map().get_spawn_points()),
        "ego_blueprint_available": world.get_blueprint_library().find(
            config["carla"]["ego_blueprint"]
        ).id,
        "npc_blueprint_available": world.get_blueprint_library().find(
            config["carla"]["npc_blueprint"]
        ).id,
        "master_seed": args.seed,
        "methods": METHODS,
        "scenario_family": "cut_in",
        "scenario_bounds": config["scenario"]["bounds"],
        "simulation_duration_s": config["scenario"]["bounds"]["simulation_duration_s"],
    }
    (output / "carla_environment.json").write_text(
        json.dumps(env, indent=2, allow_nan=False), encoding="utf-8"
    )
    config_path = output / "config.yaml"
    config_path.write_text(
        yaml.safe_dump(config, sort_keys=False), encoding="utf-8"
    )

    os.chdir(str(output))
    experiment_id = "six_method_smoke_" + timestamp
    runner = ExperimentRunner(
        config,
        experiment_id=experiment_id,
        seed=args.seed,
        config_source=str(config_path),
        experiment_role="development",
    )
    runner_module.OllamaClient = CapturingOllamaClient

    for method in METHODS:
        count = 2 if method == "proposed" else 1
        logger.info("Starting smoke test method=%s requested_runs=%d", method, count)
        try:
            runner.run(method, runs=count)
        except Exception:
            logger.exception("Smoke test method crashed: %s", method)

    experiment_root = output / "results" / "raw" / experiment_id
    results = _read_rows(experiment_root / "results.csv")
    attempts = _read_rows(experiment_root / "attempts.csv")
    by_method: Dict[str, Any] = {}
    for method in METHODS:
        method_results = [row for row in results if row.get("method") == method]
        method_attempts = [row for row in attempts if row.get("method") == method]
        feedback_rows = []
        for row in method_results:
            artifact_path = experiment_root / (row["run_id"] + ".json")
            if artifact_path.exists():
                artifact = json.loads(artifact_path.read_text(encoding="utf-8"))
                feedback_rows.append(artifact.get("feedback_used"))
        by_method[method] = {
            "attempt_count": len(method_attempts),
            "attempt_statuses": [row.get("status") for row in method_attempts],
            "result_count": len(method_results),
            "simulation_completed_count": sum(
                row.get("simulation_completed", "").lower() == "true"
                for row in method_results
            ),
            "valid_completed_count": sum(
                row.get("simulation_completed", "").lower() == "true"
                and row.get("valid", "").lower() == "true"
                for row in method_results
            ),
            "generation_failures": sum(
                row.get("status") == "generation_failed" for row in method_attempts
            ),
            "carla_or_verification_failures": sum(
                row.get("status") in {"simulation_failed", "simulation_incomplete", "verification_failed"}
                for row in method_attempts
            ),
            "scenario_ids": [row.get("scenario_id") for row in method_results],
            "feedback_present": [
                value is not None for value in feedback_rows
            ],
        }

    scenario_ids = [
        row.get("scenario_id") for row in results if row.get("scenario_id")
    ]
    report = {
        "experiment_id": experiment_id,
        "output_directory": str(output),
        "environment": env,
        "method_results": by_method,
        "total_attempts": len(attempts),
        "total_result_rows": len(results),
        "simulation_completed_count": sum(
            row.get("simulation_completed", "").lower() == "true"
            for row in results
        ),
        "valid_completed_count": sum(
            row.get("simulation_completed", "").lower() == "true"
            and row.get("valid", "").lower() == "true"
            for row in results
        ),
        "unique_scenario_ids": len(set(scenario_ids)) == len(scenario_ids),
        "all_active_methods_present": set(by_method) == set(METHODS),
        "fgbm_in_active_methods": "fgbm" in METHODS,
        "result_csv_fields": list(results[0].keys()) if results else [],
        "attempt_csv_fields": list(attempts[0].keys()) if attempts else [],
    }
    (output / "smoke_test_report.json").write_text(
        json.dumps(report, indent=2, allow_nan=False), encoding="utf-8"
    )
    logger.info(
        "Smoke validation finished: CARLA completed=%d valid_completed=%d output=%s",
        report["simulation_completed_count"],
        report["valid_completed_count"],
        output,
    )
    print(json.dumps(report, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
