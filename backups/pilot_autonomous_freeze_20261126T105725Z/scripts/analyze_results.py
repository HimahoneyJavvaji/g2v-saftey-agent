from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.analysis.metrics import recompute_run_metrics_from_artifacts, summarize
from src.analysis.plots import make_plots
from src.analysis.statistics import compare_seed_metrics, seed_level_metrics, summarize_seed_metrics
from src.config_loader import load_config


def main() -> None:
    parser = argparse.ArgumentParser(); parser.add_argument("--experiment-id", required=True); args = parser.parse_args()
    root = Path("results/raw") / args.experiment_id; files = list(root.glob("results.csv"))
    if not files:
        raise SystemExit(f"No actual results found for experiment {args.experiment_id}")
    frame = pd.read_csv(files[0])
    frame = recompute_run_metrics_from_artifacts(frame, root)
    config_path = root / "config.yaml"
    config = load_config(config_path if config_path.exists() else "config/config.yaml")
    attempts_path = root / "attempts.csv"
    attempts = pd.read_csv(attempts_path) if attempts_path.exists() else None
    runtimes = {
        path.stem.replace("method_runtime_", ""): float(pd.read_json(path, typ="series")["runtime_s"])
        for path in root.glob("method_runtime_*.json")
    }
    summary = summarize(frame, config, attempts, runtimes)
    seed_metrics = seed_level_metrics(frame, config, attempts)
    seed_summary = summarize_seed_metrics(seed_metrics)
    comparison = compare_seed_metrics(seed_metrics)
    out = root / "processed"; out.mkdir(parents=True, exist_ok=True)
    summary.to_csv(out / "summary_metrics.csv", index=False)
    seed_metrics.to_csv(out / "seed_level_metrics.csv", index=False)
    seed_summary.to_csv(out / "seed_descriptive_statistics.csv", index=False)
    comparison.to_csv(out / "statistical_comparison.csv", index=False)
    frame.to_csv(out / "scenario_level_results.csv", index=False)
    make_plots(frame, root / "figures", attempts)
    print(summary.to_string(index=False))


if __name__ == "__main__":
    main()
