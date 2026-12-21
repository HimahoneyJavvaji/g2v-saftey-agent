"""Command-line experiment entry point."""
from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.config_loader import (
    load_config,
    make_experiment_id,
    validate_attempt_ceiling,
)
from src.experiments.runner import ExperimentRunner


ACTIVE_METHODS = [
    "random",
    "search_only",
    "llm_only",
    "scenic_dsl",
    "chatscene",
    "proposed",
]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--method",
        choices=["random", "search_only", "llm_only", "scenic_dsl", "chatscene", "proposed", "all"],
        required=True,
    )
    parser.add_argument("--runs", type=int, default=None)
    parser.add_argument("--seed", type=int, default=None)
    parser.add_argument("--target-completed", type=int, default=None,
                        help="Stop each method after this many valid, completed CARLA simulations")
    parser.add_argument("--experiment-id", default=None,
                        help="Use a fixed ID; required together with --resume")
    parser.add_argument("--resume", action="store_true",
                        help="Resume an existing experiment without repeating terminal attempts")
    parser.add_argument("--config", default="config/config.yaml",
                        help="Configuration YAML for this experiment")
    parser.add_argument(
        "--experiment-role",
        choices=["development", "pilot", "holdout", "final_v3"],
        default="development",
        help="Seed role; required to keep isolated experiment seed groups",
    )
    args = parser.parse_args()
    if args.resume and not args.experiment_id:
        parser.error("--resume requires --experiment-id")
    if args.runs is not None and args.runs <= 0:
        parser.error("--runs must be positive")
    if args.target_completed is not None and args.target_completed <= 0:
        parser.error("--target-completed must be positive")
    config = load_config(args.config)
    attempt_ceiling = validate_attempt_ceiling(config)
    requested_runs = (
        args.runs
        if args.runs is not None
        else config["experiment"]["default_runs"]
    )
    requested_target = (
        args.target_completed
        if args.target_completed is not None
        else config["experiment"].get("target_completed")
    )
    if attempt_ceiling is not None and requested_runs > attempt_ceiling:
        parser.error(
            "--runs exceeds the configured per-method/seed ceiling of {}".format(
                attempt_ceiling
            )
        )
    if (
        attempt_ceiling is not None
        and requested_target is not None
        and requested_target > attempt_ceiling
    ):
        parser.error(
            "--target-completed exceeds the configured per-method/seed ceiling "
            "of {}".format(attempt_ceiling)
        )
    if args.seed is not None:
        from src.config_loader import validate_experiment_seed
        validate_experiment_seed(config, args.seed, args.experiment_role)
    logging.basicConfig(level=getattr(logging, config["experiment"]["logging_level"]), format="%(asctime)s %(levelname)s %(name)s %(message)s")
    configured_methods = config["experiment"].get("methods")
    if configured_methods is not None and list(configured_methods) != ACTIVE_METHODS:
        parser.error(
            "Configured active methods must match the six-method comparison: "
            + ", ".join(ACTIVE_METHODS)
        )
    methods = ACTIVE_METHODS if args.method == "all" else [args.method]
    experiment_id = args.experiment_id or make_experiment_id()
    runner = ExperimentRunner(
        config,
        experiment_id=experiment_id,
        seed=args.seed,
        resume=args.resume,
        config_source=args.config,
        experiment_role=args.experiment_role,
    )
    target_completed = (
        args.target_completed
        if args.target_completed is not None
        else config["experiment"].get("target_completed")
    )
    for method in methods:
        runner.run(
            method,
            requested_runs,
            target_completed=target_completed,
        )
    print(f"experiment_id: {experiment_id}")


if __name__ == "__main__":
    main()
