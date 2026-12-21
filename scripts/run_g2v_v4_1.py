"""Explicit CLI entry point for a separately recorded G2V-V4.1 run."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Optional, Sequence


WORKSPACE = Path(__file__).resolve().parents[1]
if str(WORKSPACE) not in sys.path:
    sys.path.insert(0, str(WORKSPACE))


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Run or continue a G2V-V4.1 experiment. CARLA and Ollama are "
            "contacted only when --run is supplied."
        )
    )
    parser.add_argument(
        "--config",
        default=str(WORKSPACE / "config" / "g2v_v4_1_development.yaml"),
        help="V4.1 configuration file",
    )
    parser.add_argument("--seed", type=int, required=True, help="Master seed")
    parser.add_argument(
        "--attempts",
        type=int,
        required=True,
        help="Number of sequential scenario attempts",
    )
    parser.add_argument(
        "--experiment-id",
        default=None,
        help="Unique run identifier; required when --resume is supplied",
    )
    parser.add_argument(
        "--resume",
        action="store_true",
        help=(
            "Append to an existing experiment only when its seed, budget, target, "
            "and configuration snapshot match"
        ),
    )
    parser.add_argument(
        "--run",
        action="store_true",
        help="Explicitly authorize CARLA and Ollama execution",
    )
    parser.add_argument(
        "--target-completed",
        type=int,
        default=None,
        help="Stop after this many valid completed CARLA simulations",
    )
    args = parser.parse_args(argv)
    if not args.run:
        parser.error("refusing simulator/network access without explicit --run")
    if args.attempts < 1:
        parser.error("--attempts must be a positive integer")
    if args.resume and not args.experiment_id:
        parser.error("--resume requires --experiment-id")

    from src.carla_sim.simulator import CarlaSimulator
    from src.g2v_v4_1.client import OllamaRawClient
    from src.g2v_v4_1.config import load_config
    from src.g2v_v4_1.runner import G2Vv41ExperimentRunner

    config_path = Path(args.config).resolve()
    config = load_config(config_path)
    simulator = CarlaSimulator(config)
    client = OllamaRawClient(
        config["ollama"]["host"],
        config["ollama"]["model"],
    )
    runner = G2Vv41ExperimentRunner(
        config=config,
        simulator=simulator,
        llm_client=client,
        output_root=WORKSPACE / "results" / "g2v_v4_1",
        config_snapshot=config_path.read_bytes(),
        experiment_id=args.experiment_id,
        resume=args.resume,
    )
    if args.target_completed is not None:
        if args.target_completed < 1 or args.target_completed > args.attempts:
            parser.error(
                "--target-completed must be between 1 and --attempts"
            )
    experiment_path = runner.run(
        args.seed,
        args.attempts,
        target_completed=args.target_completed,
    )
    print("G2V-V4.1 experiment records: {}".format(experiment_path))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
