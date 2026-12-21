"""Matplotlib figures generated from actual experiment records."""
from __future__ import annotations

from pathlib import Path
from typing import Optional, Union

import matplotlib.pyplot as plt
import pandas as pd


def make_plots(frame: pd.DataFrame, output: Union[str, Path], attempts: Optional[pd.DataFrame] = None) -> None:
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    if frame.empty:
        return
    grouped = frame.groupby("method")
    charts = [
        ("risk_level", "CRITICAL", "Critical Scenario Rate (completed simulations)", "critical_scenario_rate.png"),
        ("collision", True, "Collision Rate (completed simulations)", "collision_rate.png"),
        ("valid", True, "Validity Among Completed Simulations", "validity_among_completed.png"),
        ("duplicate_flag", True, "Redundancy Rate", "redundancy_rate.png"),
    ]
    for column, value, title, filename in charts:
        rates = grouped[column].apply(lambda series: (series == value).mean() * 100.0)
        ax = rates.plot(kind="bar")
        ax.set_ylabel("Percent (%)")
        ax.set_title(title)
        plt.tight_layout(); plt.savefig(output / filename, dpi=200); plt.close()
    if attempts is not None and not attempts.empty:
        done = attempts.assign(done=attempts["status"].isin(["completed", "completed_with_fallback"]))
        rates = done.groupby("method")["done"].mean() * 100.0
        ax = rates.plot(kind="bar")
        ax.set_ylabel("Percent (%)")
        ax.set_title("Requested-Budget Completion Rate")
        plt.tight_layout(); plt.savefig(output / "completion_rate.png", dpi=200); plt.close()
    for column, title, filename in [("min_ttc_s", "Minimum TTC Distribution", "minimum_ttc_distribution.png"), ("min_distance_m", "Minimum Distance Distribution", "minimum_distance_distribution.png")]:
        if column in frame.columns:
            frame.boxplot(column=column, by="method")
            plt.title(title); plt.suptitle(""); plt.tight_layout(); plt.savefig(output / filename, dpi=200); plt.close()


def make_publication_plots(
    seed_metrics: pd.DataFrame,
    output: Union[str, Path],
    feedback_metrics: Optional[pd.DataFrame] = None,
) -> None:
    """Export all comparison figures from seed-level metrics with PNG/PDF copies."""
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    if seed_metrics.empty:
        return

    methods = [method for method in ("random", "search_only", "llm_only", "scenic_dsl", "chatscene", "proposed")
               if method in set(seed_metrics["method"])]

    metric_specs = [
        ("critical_scenario_rate_pct", "Critical scenario discovery rate", "Rate (%)"),
        ("collision_rate_pct", "Collision rate", "Rate (%)"),
        ("mean_min_ttc_s", "Minimum time-to-collision", "TTC (s)"),
        ("mean_min_distance_m", "Minimum inter-vehicle distance", "Distance (m)"),
        ("redundancy_rate_pct", "Scenario redundancy", "Rate (%)"),
        ("parameter_space_diversity", "Parameter-space diversity", "Mean normalized L1 distance"),
        ("parameter_space_coverage_pct", "Marginal parameter-range coverage", "Observed range (%)"),
        ("scenario_validity_rate_pct", "Scenario validity", "Rate (%)"),
        ("carla_simulation_completion_rate_pct", "CARLA simulation completion", "Rate (%)"),
        ("simulation_completion_rate_pct", "Valid simulation completion", "Rate (%)"),
        ("average_generation_time_s", "Scenario generation time", "Time (s)"),
        ("average_simulation_runtime_s", "CARLA simulation runtime", "Time (s)"),
        ("safety_violation_rate_pct", "Safety violation rate", "Rate (%)"),
        ("near_critical_rate_pct", "Near-critical scenario rate", "Rate (%)"),
        ("llm_retry_rate_pct", "LLM retry rate", "Rate (%)"),
    ]

    from src.analysis.statistics import bootstrap_ci
    for metric, title, ylabel in metric_specs:
        figure, axis = plt.subplots(figsize=(8, 4.8))
        means, lower, upper = [], [], []
        for method in methods:
            values = pd.to_numeric(
                seed_metrics.loc[seed_metrics.method == method, metric],
                errors="coerce",
            ).dropna().tolist()
            mean_value = float(sum(values) / len(values)) if values else float("nan")
            ci_low, ci_high = bootstrap_ci(values)
            means.append(mean_value)
            lower.append(mean_value - ci_low if pd.notna(ci_low) else float("nan"))
            upper.append(ci_high - mean_value if pd.notna(ci_high) else float("nan"))
        positions = list(range(len(methods)))
        for position, mean_value, low_error, high_error in zip(positions, means, lower, upper):
            if pd.notna(mean_value):
                axis.errorbar(
                    position, mean_value,
                    yerr=[[low_error], [high_error]] if pd.notna(low_error) and pd.notna(high_error) else None,
                    fmt="o", capsize=4, color="#176B5B", ecolor="#65736E",
                )
        axis.set_xticks(positions)
        axis.set_xticklabels(methods, rotation=20, ha="right")
        axis.set_ylabel(ylabel)
        axis.set_title(title)
        axis.grid(axis="y", alpha=0.25)
        if not any(pd.notna(value) for value in means):
            axis.text(0.5, 0.5, "No finite measurements in saved experiment data",
                      ha="center", va="center", transform=axis.transAxes)
        figure.tight_layout()
        stem = metric
        figure.savefig(output / f"{stem}.png", dpi=300, bbox_inches="tight")
        figure.savefig(output / f"{stem}.pdf", bbox_inches="tight")
        plt.close(figure)

    figure, axis = plt.subplots(figsize=(9, 5))
    for method in methods:
        rows = seed_metrics[seed_metrics.method == method].sort_values("master_seed")
        axis.plot(rows["master_seed"].astype(str), rows["critical_scenario_rate_pct"],
                  marker="o", linewidth=1.5, label=method)
    axis.set_xlabel("Independent master seed")
    axis.set_ylabel("Critical scenario discovery rate (%)")
    axis.set_title("Critical scenario discovery across seeds")
    axis.grid(alpha=0.25)
    axis.legend(title="Method")
    figure.tight_layout()
    figure.savefig(output / "critical_discovery_across_seeds.png", dpi=300, bbox_inches="tight")
    figure.savefig(output / "critical_discovery_across_seeds.pdf", bbox_inches="tight")
    plt.close(figure)

    overall_specs = metric_specs[:2] + [metric_specs[2], metric_specs[5]]
    figure, axes = plt.subplots(2, 2, figsize=(12, 8))
    for axis, (metric, title, ylabel) in zip(axes.flat, overall_specs):
        for position, method in enumerate(methods):
            values = pd.to_numeric(
                seed_metrics.loc[seed_metrics.method == method, metric],
                errors="coerce",
            ).dropna().tolist()
            if not values:
                continue
            mean_value = float(sum(values) / len(values))
            ci_low, ci_high = bootstrap_ci(values)
            error = [[mean_value - ci_low], [ci_high - mean_value]] if pd.notna(ci_low) and pd.notna(ci_high) else None
            axis.errorbar(position, mean_value, yerr=error, fmt="o", capsize=4,
                          color="#176B5B", ecolor="#65736E")
        axis.set_xticks(range(len(methods)))
        axis.set_xticklabels(methods, rotation=20, ha="right")
        axis.set_ylabel(ylabel)
        axis.set_title(title)
        axis.grid(axis="y", alpha=0.25)
    figure.suptitle("Method comparison across separate metrics; no composite score")
    figure.tight_layout()
    figure.savefig(output / "overall_method_comparison.png", dpi=300, bbox_inches="tight")
    figure.savefig(output / "overall_method_comparison.pdf", bbox_inches="tight")
    plt.close(figure)

    if feedback_metrics is not None and not feedback_metrics.empty:
        feedback_methods = [
            method for method in ("proposed",)
            if method in set(feedback_metrics["method"])
        ]
        figure, axis = plt.subplots(figsize=(7, 4.5))
        for position, method in enumerate(feedback_methods):
            values = pd.to_numeric(
                feedback_metrics.loc[
                    feedback_metrics.method == method,
                    "guidance_adherence_pct",
                ],
                errors="coerce",
            ).dropna().tolist()
            if not values:
                continue
            mean_value = float(sum(values) / len(values))
            ci_low, ci_high = bootstrap_ci(values)
            error = (
                [[mean_value - ci_low], [ci_high - mean_value]]
                if pd.notna(ci_low) and pd.notna(ci_high) else None
            )
            axis.errorbar(
                position, mean_value, yerr=error, fmt="o", capsize=4,
                color="#176B5B", ecolor="#65736E",
            )
        axis.set_xticks(range(len(feedback_methods)))
        axis.set_xticklabels(feedback_methods)
        axis.set_ylabel("Guidance adherence (%)")
        axis.set_title("Observed uptake of verification-guided mutation")
        axis.set_ylim(0, 105)
        axis.grid(axis="y", alpha=0.25)
        figure.tight_layout()
        figure.savefig(output / "feedback_guidance_adherence.png", dpi=300, bbox_inches="tight")
        figure.savefig(output / "feedback_guidance_adherence.pdf", bbox_inches="tight")
        plt.close(figure)


def make_scenario_distribution_plots(
    frame: pd.DataFrame, output: Union[str, Path]
) -> None:
    """Plot run-level TTC and distance distributions descriptively."""
    output = Path(output)
    methods = [method for method in ("random", "search_only", "llm_only", "scenic_dsl", "chatscene", "proposed")
               if method in set(frame["method"])]
    for column, title, ylabel, stem in [
        ("min_ttc_s", "Per-run minimum finite TTC by method", "Minimum TTC (s)", "scenario_minimum_ttc"),
        ("min_distance_m", "Per-run minimum inter-vehicle distance by method", "Minimum distance (m)", "scenario_minimum_distance"),
    ]:
        figure, axis = plt.subplots(figsize=(8, 4.8))
        values = []
        positions = []
        for position, method in enumerate(methods, start=1):
            method_values = pd.to_numeric(
                frame.loc[
                    (frame.method == method)
                    & frame["valid"].map(lambda value: value is True or str(value).strip().lower() in {"true", "1"}),
                    column,
                ],
                errors="coerce",
            ).replace([float("inf"), -float("inf")], float("nan")).dropna().tolist()
            if method_values:
                values.append(method_values)
                positions.append(position)
                axis.text(position, 0.02, f"n={len(method_values)}",
                          ha="center", va="bottom", transform=axis.get_xaxis_transform(),
                          fontsize=8)
            else:
                axis.text(position, 0.5, "no finite data",
                          ha="center", va="center", rotation=90,
                          transform=axis.get_xaxis_transform(), fontsize=8)
        if values:
            axis.boxplot(values, positions=positions, showmeans=True)
        axis.set_xticks(range(1, len(methods) + 1))
        axis.set_xticklabels(methods)
        axis.set_ylabel(ylabel)
        axis.set_title(title + " (scenario-level descriptive; seeds are clustered)")
        axis.grid(axis="y", alpha=0.25)
        figure.tight_layout()
        figure.savefig(output / f"{stem}.png", dpi=300, bbox_inches="tight")
        figure.savefig(output / f"{stem}.pdf", bbox_inches="tight")
        plt.close(figure)
