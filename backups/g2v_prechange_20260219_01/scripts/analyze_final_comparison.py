"""Combine the three final experiment runs and generate one reproducible summary."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.analysis.metrics import recompute_run_metrics_from_artifacts, summarize
from src.analysis.statistics import compare_methods
from src.config_loader import load_config

REQUIRED = {
    "method", "valid", "collision", "risk_level", "min_ttc_s", "min_distance_m",
    "duplicate_flag", "ego_speed_kmh", "npc_speed_kmh", "initial_distance_m",
    "cut_in_time_s", "simulation_duration_s", "traffic_density", "weather",
}


def load_run(experiment_id: str) -> pd.DataFrame:
    path = Path("results/raw") / experiment_id / "results.csv"
    if not path.exists():
        raise SystemExit(f"Missing results.csv for experiment {experiment_id}: {path}")
    frame = pd.read_csv(path)
    missing = sorted(REQUIRED - set(frame.columns))
    if missing:
        raise SystemExit(
            f"Experiment {experiment_id} is missing required columns: {', '.join(missing)}"
        )
    frame["experiment_id"] = experiment_id
    return frame


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--random-id", required=True)
    parser.add_argument("--llm-id", required=True)
    parser.add_argument("--proposed-id", required=True)
    args = parser.parse_args()

    frame = pd.concat(
        [load_run(args.random_id), load_run(args.llm_id), load_run(args.proposed_id)],
        ignore_index=True,
    )
    frame = recompute_run_metrics_from_artifacts(
        frame,
        Path("results/raw"),
    )
    config = load_config()
    out = Path("results/processed")
    out.mkdir(parents=True, exist_ok=True)

    summary = summarize(frame, config)
    summary.to_csv(out / "final_summary_metrics.csv", index=False)
    frame.to_csv(out / "final_scenario_level_results.csv", index=False)
    compare_methods(frame).to_csv(out / "final_statistical_comparison.csv", index=False)

    print("Final combined summary:")
    print(summary.to_string(index=False))
    print(f"\\nTotal completed result rows: {len(frame)}")
    print(f"Saved to: {out}")


if __name__ == "__main__":
    main()
