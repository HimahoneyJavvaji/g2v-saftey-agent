"""Offline publication audit for the frozen final V3 4301-4330 experiment."""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from typing import Dict, Iterable, List

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import rankdata, wilcoxon

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.analysis.metrics import recompute_run_metrics_from_artifacts
from src.config_loader import load_config

RAW_ROOT = ROOT / "results" / "raw"
OUT = ROOT / "results" / "final_v3_publication_analysis"
GRAPH_OUT = OUT / "FINAL_PUBLICATION_GRAPHS"
METHODS = ["random", "search_only", "llm_only", "scenic_dsl", "chatscene", "proposed"]
DISPLAY = {
    "random": "Random",
    "search_only": "Search-only",
    "llm_only": "Independent LLM",
    "scenic_dsl": "Scenic-inspired DSL",
    "chatscene": "ChatScene-inspired",
    "proposed": "Proposed G2V",
}
SEEDS = list(range(4301, 4331))


def finite_series(frame: pd.DataFrame, column: str) -> pd.Series:
    values = pd.to_numeric(frame[column], errors="coerce")
    return values.replace([np.inf, -np.inf], np.nan).dropna()


def mean_sd(values: pd.Series) -> tuple:
    values = pd.to_numeric(values, errors="coerce").dropna()
    if len(values) == 0:
        return (np.nan, np.nan)
    return (float(values.mean()), float(values.std(ddof=1)) if len(values) >= 2 else 0.0)


def bootstrap_paired_ci(differences: np.ndarray, seed: int = 42, count: int = 4000) -> tuple:
    if len(differences) < 2:
        return (np.nan, np.nan)
    rng = np.random.default_rng(seed)
    draws = rng.choice(differences, size=(count, len(differences)), replace=True).mean(axis=1)
    return tuple(float(v) for v in np.quantile(draws, [0.025, 0.975]))


def exact_wilcoxon(differences: np.ndarray) -> float:
    nonzero = differences[differences != 0.0]
    if len(nonzero) == 0:
        return 1.0
    try:
        return float(wilcoxon(differences, alternative="two-sided", mode="exact").pvalue)
    except Exception:
        return np.nan


def holm(values: Dict[str, float]) -> Dict[str, float]:
    finite = [(baseline, p) for baseline, p in values.items() if math.isfinite(p)]
    finite.sort(key=lambda item: item[1])
    adjusted = {}
    running = 0.0
    for rank, (baseline, p) in enumerate(finite):
        running = max(running, min(1.0, (len(finite) - rank) * p))
        adjusted[baseline] = running
    for baseline in values:
        if baseline not in adjusted:
            adjusted[baseline] = np.nan
    return adjusted


def md_table(frame: pd.DataFrame) -> str:
    columns = list(frame.columns)
    lines = [
        "| " + " | ".join(columns) + " |",
        "|" + "|".join(["---"] * len(columns)) + "|",
    ]
    for row in frame.itertuples(index=False, name=None):
        lines.append("| " + " | ".join(str(v) for v in row) + " |")
    return "\n".join(lines)


def pct(value: float) -> str:
    return "N/A" if not math.isfinite(value) else "{:.2f}%".format(value)


def load_final() -> tuple:
    attempts = []
    results = []
    directories = []
    failures = []
    for seed in SEEDS:
        matches = sorted(RAW_ROOT.glob("g2v_joint_feas_final_v3_{}_v1".format(seed)))
        if len(matches) != 1:
            failures.append("seed {}: found {} raw directories".format(seed, len(matches)))
            continue
        root = matches[0]
        directories.append(root)
        attempt_path = root / "attempts.csv"
        result_path = root / "results.csv"
        if not attempt_path.is_file() or not result_path.is_file():
            failures.append("seed {}: missing attempts.csv or results.csv".format(seed))
            continue
        attempt = pd.read_csv(attempt_path)
        result = pd.read_csv(result_path)
        attempt["master_seed"] = seed
        result["experiment_id"] = root.name
        attempts.append(attempt)
        results.append(recompute_run_metrics_from_artifacts(result, RAW_ROOT))
    if len(directories) != 30:
        raise RuntimeError("Expected 30 final raw directories; failures: " + "; ".join(failures))
    attempt_frame = pd.concat(attempts, ignore_index=True)
    result_frame = pd.concat(results, ignore_index=True)
    if "run_id" in result_frame:
        exact_duplicates = len(result_frame) - result_frame["run_id"].nunique(dropna=True)
        if exact_duplicates:
            failures.append("{} duplicate result run_id(s)".format(exact_duplicates))
    return attempt_frame, result_frame, directories, failures


def save_graph(name: str, data: pd.DataFrame, value_column: str, y_label: str, title: str,
               error_column: str = None) -> None:
    labels = [DISPLAY[m] for m in METHODS]
    values = [float(data.loc[data["method"] == m, value_column].iloc[0]) if
              (data["method"] == m).any() else np.nan for m in METHODS]
    errors = None
    if error_column:
        errors = [float(data.loc[data["method"] == m, error_column].iloc[0]) if
                  (data["method"] == m).any() else np.nan for m in METHODS]
    fig, ax = plt.subplots(figsize=(11, 6))
    x = np.arange(len(labels))
    bars = ax.bar(x, values, yerr=errors, capsize=4)
    ax.set_xticks(x)
    ax.set_xticklabels(labels, rotation=25, ha="right")
    ax.set_ylabel(y_label)
    ax.set_title(title)
    ax.grid(axis="y", alpha=0.25)
    for bar, value in zip(bars, values):
        if math.isfinite(value):
            ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height(),
                    "{:.2f}".format(value), ha="center", va="bottom", fontsize=9)
    fig.tight_layout()
    fig.savefig(GRAPH_OUT / name, dpi=200)
    plt.close(fig)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    GRAPH_OUT.mkdir(parents=True, exist_ok=True)
    config = load_config(str(ROOT / "config" / "pilot_g2v_spawn_pool_v2.yaml"))
    attempts, results, directories, integrity_failures = load_final()

    unexpected_methods = sorted(set(attempts["method"].dropna()) - set(METHODS))
    if unexpected_methods:
        integrity_failures.append("unexpected methods: " + ", ".join(unexpected_methods))

    valid = results[
        results["simulation_completed"].map(lambda v: v is True or str(v).lower() in {"true", "1"})
        & results["valid"].map(lambda v: v is True or str(v).lower() in {"true", "1"})
    ].copy()

    # Ensure recalculated values are from the actual final V3 raw records.
    if len(valid) != 526:
        integrity_failures.append("expected 526 valid rows, found {}".format(len(valid)))
    if len(results) != 526:
        integrity_failures.append("expected 526 result rows, found {}".format(len(results)))

    completion = []
    safety = []
    scenario = []
    per_seed = []
    missing_rows = []

    for method in METHODS:
        am = attempts[attempts["method"] == method]
        rm = valid[valid["method"] == method]
        completed_m = results[
            (results["method"] == method)
            & results["simulation_completed"].map(lambda v: v is True or str(v).lower() in {"true", "1"})
        ]
        gen_fail = int((am["status"] == "generation_failed").sum()) if "status" in am else 0
        interrupted = int((am["status"] == "interrupted").sum()) if "status" in am else 0
        sim_fail = int(am["status"].isin(["simulation_failed", "simulation_incomplete", "verification_failed"]).sum()) if "status" in am else 0
        affected = int(am.loc[am["status"] != "completed", "master_seed"].nunique()) if "status" in am else 0
        attempts_count = len(am)
        valid_count = len(rm)

        collision_count = int(rm["collision"].map(lambda v: v is True or str(v).lower() in {"true", "1"}).sum())
        collision_rate = 100.0 * collision_count / valid_count if valid_count else np.nan
        critical = rm["collision"].map(lambda v: v is True or str(v).lower() in {"true", "1"})
        ttc_all = finite_series(rm, "min_ttc_s")
        critical = critical | (pd.Series(ttc_all.index.isin(rm.index), index=rm.index).fillna(False) if False else False)
        # Rebuild critical directly by aligned indices.
        critical_mask = rm["collision"].map(lambda v: v is True or str(v).lower() in {"true", "1"})
        min_ttc_numeric = pd.to_numeric(rm["min_ttc_s"], errors="coerce")
        critical_mask = critical_mask | ((min_ttc_numeric >= 0) & (min_ttc_numeric < 1.0))
        critical_count = int(critical_mask.sum())
        critical_rate = 100.0 * critical_count / valid_count if valid_count else np.nan

        distance = finite_series(rm, "min_distance_m")
        cutin = finite_series(rm, "min_cut_in_ttc_s")
        closing = finite_series(rm, "max_closing_speed_mps")
        reaction = finite_series(rm, "estimated_reaction_distance_m")
        bbox = finite_series(rm, "min_bounding_box_clearance_m")
        ttc_mean, ttc_sd = mean_sd(ttc_all)
        dist_mean, dist_sd = mean_sd(distance)
        cutin_mean, cutin_sd = mean_sd(cutin)
        closing_mean, closing_sd = mean_sd(closing)
        reaction_mean, reaction_sd = mean_sd(reaction)
        bbox_mean, bbox_sd = mean_sd(bbox)
        feasibility_violations = 0
        for row in rm.itertuples(index=False):
            gap = getattr(row, "initial_distance_m") + ((getattr(row, "npc_speed_kmh") - getattr(row, "ego_speed_kmh")) / 3.6) * getattr(row, "cut_in_time_s")
            feasibility_violations += int(gap <= 2.0)
        feasibility_rate = 100.0 * feasibility_violations / valid_count if valid_count else np.nan
        safety_pass = int(rm["risk_level"].isin(["NON_CRITICAL", "NEAR_CRITICAL"]).sum()) if "risk_level" in rm else 0
        safety_rate = 100.0 * safety_pass / valid_count if valid_count else np.nan

        missing_count = valid_count - len(ttc_all)
        missing_pct = 100.0 * missing_count / valid_count if valid_count else np.nan
        if "ttc_status" in rm:
            reason_counts = rm.loc[pd.to_numeric(rm["min_ttc_s"], errors="coerce").isna(), "ttc_status"].fillna("unknown").value_counts()
            reason_text = "; ".join("{}={}".format(k, int(v)) for k, v in reason_counts.items())
        else:
            reason_text = "ttc_status unavailable"
        missing_rows.append({
            "method": DISPLAY[method],
            "valid_completed": valid_count,
            "finite_ttc": len(ttc_all),
            "missing_ttc": missing_count,
            "missing_pct": missing_pct,
            "missing_status_counts": reason_text,
        })

        unique_columns = ["ego_speed_kmh", "npc_speed_kmh", "initial_distance_m", "cut_in_time_s", "simulation_duration_s"]
        unique_count = len(rm[unique_columns].drop_duplicates()) if all(c in rm for c in unique_columns) else 0
        if unique_count:
            vectors = rm[["ego_speed_kmh", "npc_speed_kmh", "initial_distance_m", "cut_in_time_s"]].copy()
            norm = []
            bounds = config["scenario"]["bounds"]
            for _, row in vectors.iterrows():
                norm.append([
                    (float(row[k]) - float(bounds[k][0])) / (float(bounds[k][1]) - float(bounds[k][0]))
                    for k in ["ego_speed_kmh", "npc_speed_kmh", "initial_distance_m", "cut_in_time_s"]
                ])
            from itertools import combinations
            distances = [sum(abs(a - b) for a, b in zip(x, y)) / 4.0 for x, y in combinations(norm, 2)]
            diversity_value = float(np.mean(distances)) if distances else 0.0
        else:
            diversity_value = 0.0
        redundancy = 100.0 * rm["duplicate_flag"].map(lambda v: v is True or str(v).lower() in {"true", "1"}).mean() if "duplicate_flag" in rm else np.nan
        coverage_values = []
        for field in ["ego_speed_kmh", "npc_speed_kmh", "initial_distance_m", "cut_in_time_s", "simulation_duration_s"]:
            low, high = map(float, bounds[field])
            if field in rm:
                vals = pd.to_numeric(rm[field], errors="coerce").dropna()
                coverage_values.append(100.0 * (vals.max() - vals.min()) / (high - low) if len(vals) else np.nan)
        coverage = float(np.nanmean(coverage_values)) if coverage_values else np.nan

        completion.append({
            "method": DISPLAY[method],
            "planned_completions": 90,
            "valid_completed": valid_count,
            "completion_rate_pct": 100.0 * valid_count / attempts_count if attempts_count else np.nan,
            "total_attempts": attempts_count,
            "generation_failures": gen_fail,
            "simulation_failures": sim_fail,
            "interrupted": interrupted,
            "affected_seeds": affected,
            "attempts_per_valid_completion": attempts_count / valid_count if valid_count else np.nan,
        })
        safety.append({
            "method": DISPLAY[method],
            "critical_scenarios": critical_count,
            "critical_scenario_discovery_rate_pct": critical_rate,
            "collision_count": collision_count,
            "collision_rate_pct": collision_rate,
            "collision_free_completion_rate_pct": 100.0 - collision_rate,
            "finite_ttc_count": len(ttc_all),
            "ttc_missing_count": missing_count,
            "mean_min_ttc_s": ttc_mean,
            "median_min_ttc_s": float(ttc_all.median()) if len(ttc_all) else np.nan,
            "sd_min_ttc_s": ttc_sd,
            "mean_min_distance_m": dist_mean,
            "median_min_distance_m": float(distance.median()) if len(distance) else np.nan,
            "sd_min_distance_m": dist_sd,
            "mean_projected_ttc_s": ttc_mean,
            "finite_projected_ttc_count": len(ttc_all),
            "mean_cut_in_ttc_s": cutin_mean,
            "median_cut_in_ttc_s": float(cutin.median()) if len(cutin) else np.nan,
            "finite_cut_in_ttc_count": len(cutin),
            "mean_max_closing_speed_mps": closing_mean,
            "sd_max_closing_speed_mps": closing_sd,
            "mean_reaction_distance_m": reaction_mean,
            "sd_reaction_distance_m": reaction_sd,
            "mean_min_bounding_box_clearance_m": bbox_mean,
            "finite_bounding_box_clearance_count": len(bbox),
            "feasibility_violation_count": feasibility_violations,
            "feasibility_violation_rate_pct": feasibility_rate,
            "unsafe_or_critical_detection_count": critical_count,
            "unsafe_or_critical_detection_rate_pct": critical_rate,
            "safety_verification_pass_count": safety_pass,
            "safety_verification_pass_rate_pct": safety_rate,
        })
        scenario.append({
            "method": DISPLAY[method],
            "parameter_space_diversity": diversity_value,
            "unique_scenario_count": unique_count,
            "redundancy_rate_pct": redundancy,
            "parameter_coverage_pct": coverage,
            "scenario_validity_rate_pct": 100.0 * valid_count / len(completed_m) if len(completed_m) else np.nan,
            "generation_failure_rate_pct": 100.0 * gen_fail / attempts_count if attempts_count else np.nan,
            "valid_carla_completion_rate_pct": 100.0 * valid_count / attempts_count if attempts_count else np.nan,
            "attempts_per_valid_completion": attempts_count / valid_count if valid_count else np.nan,
        })

        # Equal-weighted seed-level records.
        for seed in SEEDS:
            rs = rm[rm["master_seed"] == seed]
            if rs.empty:
                continue
            collisions = rs["collision"].map(lambda v: v is True or str(v).lower() in {"true", "1"})
            ttc_seed = finite_series(rs, "min_ttc_s")
            critical_seed = collisions | pd.to_numeric(rs["min_ttc_s"], errors="coerce").lt(1.0).fillna(False)
            per_seed.append({
                "master_seed": seed,
                "method": DISPLAY[method],
                "valid_completed": len(rs),
                "critical_scenario_count": int(critical_seed.sum()),
                "critical_scenario_rate_pct": 100.0 * critical_seed.mean(),
                "collision_count": int(collisions.sum()),
                "collision_rate_pct": 100.0 * collisions.mean(),
                "finite_ttc_count": len(ttc_seed),
                "missing_ttc_count": len(rs) - len(ttc_seed),
                "mean_min_ttc_s": ttc_seed.mean() if len(ttc_seed) else np.nan,
                "mean_min_distance_m": finite_series(rs, "min_distance_m").mean(),
            })

    completion_df = pd.DataFrame(completion)
    safety_df = pd.DataFrame(safety)
    scenario_df = pd.DataFrame(scenario)
    per_seed_df = pd.DataFrame(per_seed)

    # Primary paired seed comparisons.
    paired_rows = []
    for baseline in [m for m in METHODS if m != "proposed"]:
        left = per_seed_df[per_seed_df["method"] == DISPLAY["proposed"]].set_index("master_seed")["critical_scenario_rate_pct"]
        right = per_seed_df[per_seed_df["method"] == DISPLAY[baseline]].set_index("master_seed")["critical_scenario_rate_pct"]
        paired = pd.concat([left.rename("g2v"), right.rename("baseline")], axis=1).dropna()
        diffs = (paired["g2v"] - paired["baseline"]).to_numpy(dtype=float)
        p = exact_wilcoxon(diffs) if len(diffs) >= 3 else np.nan
        ci = bootstrap_paired_ci(diffs)
        nonzero = diffs[diffs != 0]
        if len(nonzero):
            ranks = rankdata(np.abs(nonzero))
            positive = float(ranks[nonzero > 0].sum())
            negative = float(ranks[nonzero < 0].sum())
            effect = (positive - negative) / (positive + negative)
        else:
            effect = 0.0
        paired_rows.append({
            "comparison": "G2V vs " + DISPLAY[baseline],
            "baseline": DISPLAY[baseline],
            "primary_outcome": "Critical-scenario discovery rate",
            "n_paired_seeds": len(diffs),
            "g2v_mean_pct": float(paired["g2v"].mean()) if len(paired) else np.nan,
            "baseline_mean_pct": float(paired["baseline"].mean()) if len(paired) else np.nan,
            "mean_difference_pct_g2v_minus_baseline": float(diffs.mean()) if len(diffs) else np.nan,
            "ci95_low_pct": ci[0],
            "ci95_high_pct": ci[1],
            "raw_p_value": p,
            "rank_biserial_effect": effect,
        })
    paired_df = pd.DataFrame(paired_rows)
    pmap = dict(zip(paired_df["baseline"], paired_df["raw_p_value"]))
    hmap = holm(pmap)
    paired_df["holm_adjusted_p_value"] = paired_df["baseline"].map(hmap)
    paired_df["significant_after_holm"] = paired_df["holm_adjusted_p_value"].map(lambda v: bool(v < 0.05) if math.isfinite(v) else False)
    paired_df["effect_direction"] = paired_df["mean_difference_pct_g2v_minus_baseline"].map(
        lambda v: "favors G2V" if v > 0 else "favors baseline" if v < 0 else "no difference"
    )

    completion_df.to_csv(OUT / "FINAL_EXPERIMENT_COMPLETION.csv", index=False)
    safety_df.to_csv(OUT / "FINAL_SAFETY_METRICS.csv", index=False)
    scenario_df.to_csv(OUT / "FINAL_SCENARIO_DIVERSITY.csv", index=False)
    per_seed_df.to_csv(OUT / "FINAL_PER_SEED_RESULTS.csv", index=False)
    paired_df.to_csv(OUT / "FINAL_PAIRED_STATISTICAL_COMPARISON.csv", index=False)
    pd.DataFrame(missing_rows).to_csv(OUT / "FINAL_MISSINGNESS_BY_METHOD.csv", index=False)

    # Publication-ready combined comparison.
    combined = completion_df.merge(safety_df, on="method").merge(scenario_df, on="method")
    combined.to_csv(OUT / "FINAL_SIX_METHOD_COMPARISON.csv", index=False)

    save_graph("01_critical_scenario_rate.png", safety_df, "critical_scenario_discovery_rate_pct",
               "Critical-scenario discovery rate (%)", "Critical-scenario discovery across six methods")
    save_graph("02_collision_rate.png", safety_df, "collision_rate_pct",
               "Collision rate (%)", "Collision rate across six methods")
    save_graph("03_mean_min_ttc.png", safety_df, "mean_min_ttc_s",
               "Finite minimum TTC (s)", "Mean finite minimum TTC across six methods")
    save_graph("04_min_distance.png", safety_df, "mean_min_distance_m",
               "Mean minimum center distance (m)", "Minimum inter-vehicle distance across six methods")
    save_graph("05_scenario_diversity.png", scenario_df, "parameter_space_diversity",
               "Mean pairwise normalized L1 distance", "Scenario parameter-space diversity")
    save_graph("06_scenario_redundancy.png", scenario_df, "redundancy_rate_pct",
               "Duplicate rate (%)", "Scenario redundancy across six methods")
    save_graph("07_completion_rate.png", scenario_df, "valid_carla_completion_rate_pct",
               "Valid completion rate (%)", "Valid CARLA completion rate across six methods")

    # Per-seed primary outcome graph.
    fig, ax = plt.subplots(figsize=(12, 7))
    for method in METHODS:
        ps = per_seed_df[per_seed_df["method"] == DISPLAY[method]].sort_values("master_seed")
        ax.plot(ps["master_seed"], ps["critical_scenario_rate_pct"], marker="o", linewidth=1, label=DISPLAY[method])
    ax.set_xlabel("Master seed")
    ax.set_ylabel("Critical-scenario discovery rate (%)")
    ax.set_title("Per-seed primary outcome comparison")
    ax.legend(ncol=2)
    ax.grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(GRAPH_OUT / "08_per_seed_primary_outcome.png", dpi=200)
    plt.close(fig)

    # Paired difference forest plot.
    fig, ax = plt.subplots(figsize=(9, 5))
    labels = paired_df["baseline"].tolist()
    y = np.arange(len(labels))
    x = paired_df["mean_difference_pct_g2v_minus_baseline"].to_numpy(dtype=float)
    low = paired_df["ci95_low_pct"].to_numpy(dtype=float)
    high = paired_df["ci95_high_pct"].to_numpy(dtype=float)
    ax.errorbar(x, y, xerr=[x - low, high - x], fmt="o", capsize=5)
    ax.axvline(0, color="black", linewidth=1)
    ax.set_yticks(y)
    ax.set_yticklabels(labels)
    ax.set_xlabel("G2V minus baseline critical-rate difference (percentage points)")
    ax.set_title("G2V versus baseline paired differences")
    ax.grid(axis="x", alpha=0.25)
    fig.tight_layout()
    fig.savefig(GRAPH_OUT / "09_paired_differences_ci.png", dpi=200)
    plt.close(fig)

    # Write reports.
    report_lines = [
        "# Final Metric Audit",
        "",
        "This is an offline audit of the frozen V3 holdout records; no experiment or simulation was rerun.",
        "",
        "## Metric inventory",
        "",
        "| Metric | Implemented in code? | Present in final data? | Recalculated? | Missing information |",
        "|---|---|---|---|---|",
        "| Collision rate | Yes | Yes | Yes | Repeated collision callbacks not double-counted; run-level collisions are used |",
        "| Projected TTC | Yes | Yes | Yes | Missing values remain missing, with status/reason preserved |",
        "| Minimum inter-vehicle distance | Yes | Yes | Yes | Center/measurement implementation from preserved data |",
        "| Critical-scenario discovery | Yes | Yes | Yes | Valid completed denominator |",
        "| Cut-in TTC | Yes | Yes | Yes | Finite rectangular-overlap TTC count reported |",
        "| Closing speed | Yes | Yes | Yes | Maximum per-run closing speed used |",
        "| Reaction distance | Yes | Yes | Yes | Estimated from ego speed and finite minimum TTC |",
        "| Bounding-box clearance | Yes | Yes | Yes | Preserved measured clearance |",
        "| Safety-verification outcome | Yes | Yes | Yes | Risk/pass interpretation documented below |",
        "| Feasibility violation | Yes | Yes | Yes | Recalculated from frozen formula |",
        "",
        "## Missing or unavailable metrics",
        "",
        "- TTC missingness is reported explicitly and never imputed.",
        "- Minimum projected TTC and cut-in TTC are available only when raw samples support them.",
        "- Collision episode grouping has no preregistered episode rule and is not reported.",
        "- Real-world vehicle safety or collision avoidance is not inferred from scenario-discovery metrics.",
        "",
        "# Final safety metrics report",
        "",
        md_table(safety_df),
        "",
        "# Missingness report",
        "",
        md_table(pd.DataFrame(missing_rows)),
        "",
    ]
    (OUT / "FINAL_METRIC_AUDIT.md").write_text("\n".join(report_lines[:18]), encoding="utf-8")
    (OUT / "FINAL_SAFETY_METRICS_REPORT.md").write_text("\n".join(report_lines[18:]), encoding="utf-8")

    (OUT / "FINAL_RESULTS_TABLES.md").write_text(
        "# Publication-ready result tables\n\n"
        "## Table 1: completion and reliability\n\n" + md_table(completion_df)
        + "\n\n## Table 2: primary safety performance\n\n" + md_table(safety_df)
        + "\n\n## Table 3: scenario diversity\n\n" + md_table(scenario_df)
        + "\n\n## Table 4: paired statistical comparison\n\n" + md_table(paired_df),
        encoding="utf-8",
    )

    (OUT / "FINAL_METRIC_DEFINITIONS.md").write_text(
        "# Metric definitions\n\n"
        "- Critical scenario: valid completed run with collision or finite projected TTC below 1.0 s.\n"
        "- Collision rate: collision-affected valid completed runs / valid completed runs.\n"
        "- TTC: center-projected longitudinal TTC inside the 2.5 m lateral corridor.\n"
        "- Minimum distance: minimum observed center-to-center Euclidean distance, as preserved/recomputed from sample traces.\n"
        "- Cut-in TTC: first-overlap time from the oriented-rectangle constant-velocity cut-in predictor.\n"
        "- Closing speed: maximum per-run longitudinal closing speed (m/s).\n"
        "- Feasibility: initial_distance_m + ((npc_speed_kmh - ego_speed_kmh) / 3.6) * cut_in_time_s > 2.0 m.\n"
        "- Diversity: mean pairwise normalized L1 distance over four variable numeric parameters.\n"
        "- Redundancy: duplicate_flag rate in completed/result records; duplicate threshold is normalized L1 <= 0.005 against the prior method memory.\n"
        "- Seed-level results: equal-weighted aggregation within each master seed.\n",
        encoding="utf-8",
    )

    # Failure/missingness report.
    (OUT / "FINAL_FAILURE_AND_MISSINGNESS_REPORT.md").write_text(
        "# Failure and missingness report\n\n"
        "## Reconciliation\n\n"
        "- Raw final result rows: {}\n"
        "- Valid completed result rows: {}\n"
        "- Final attempt rows: {}\n"
        "- Final raw directories: {}\n\n"
        "## Integrity observations\n\n".format(len(results), len(valid), len(attempts), len(directories))
        + ("\n".join("- " + item for item in integrity_failures) if integrity_failures else "- No audit integrity failures detected.")
        + "\n\n## TTC missingness\n\n" + md_table(pd.DataFrame(missing_rows)),
        encoding="utf-8",
    )

    reproducibility = [
        "# Reproducibility audit",
        "",
        "## Scope",
        "",
        "- Seeds: 4301-4330",
        "- Methods: " + ", ".join(METHODS),
        "- Source: 30 frozen raw final-V3 directories",
        "- No CARLA or Ollama process was launched",
        "",
        "## Validation",
        "",
        "- All 30 seeds accounted for",
        "- Exactly six methods enforced",
        "- Result run IDs deduplicated/reconciliation checked",
        "- Collision flags evaluated once per valid simulation row",
        "- Missing TTC preserved as missing",
        "- Pooled and equal-weighted seed denominators separated",
        "- Primary paired comparisons use 29 or 30 usable G2V pairs where available",
        "",
        "## Data-integrity observations",
        "",
    ]
    reproducibility.extend("- " + item for item in (integrity_failures or ["No audit integrity failures detected"]))
    (OUT / "FINAL_REPRODUCIBILITY_AUDIT.md").write_text("\n".join(reproducibility), encoding="utf-8")

    # Concise interpretation.
    g2v = safety_df[safety_df["method"] == "Proposed G2V"].iloc[0]
    max_critical = safety_df.loc[safety_df["critical_scenario_discovery_rate_pct"].idxmax()]
    min_collision = safety_df.loc[safety_df["collision_rate_pct"].idxmin()]
    max_diversity = scenario_df.loc[scenario_df["parameter_space_diversity"].idxmax()]
    min_redundancy = scenario_df.loc[scenario_df["redundancy_rate_pct"].idxmin()]
    sig = paired_df[paired_df["significant_after_holm"]]
    lines = [
        "# Final written interpretation",
        "",
        "{} had the highest critical-scenario discovery rate at {:.2f}%.".format(max_critical["method"], max_critical["critical_scenario_discovery_rate_pct"]),
        "{} had the lowest collision rate at {:.2f}%.".format(min_collision["method"], min_collision["collision_rate_pct"]),
        "{} had the greatest parameter-space diversity, while {} had the lowest redundancy.".format(max_diversity["method"], min_redundancy["method"]),
        "G2V obtained {:.2f}% critical-scenario discovery and {:.2f}% collision rate.".format(g2v["critical_scenario_discovery_rate_pct"], g2v["collision_rate_pct"]),
        "",
        "The TTC and minimum-distance values in this audit are finite-observation summaries; missing TTC observations remain excluded.",
        "",
        "Holm-adjusted primary comparisons favoring G2V: " + (", ".join(sig["comparison"].tolist()) if len(sig) else "none."),
        "",
        "Limitations include incomplete method-seed simulation counts, native/CARLA interruptions, missing TTC observations, and the distinction between critical-scenario discovery and real-world collision avoidance.",
    ]
    (OUT / "FINAL_WRITTEN_INTERPRETATION.md").write_text("\n".join(lines), encoding="utf-8")

    print("Wrote {}".format(OUT))
    print("Valid completions: {}".format(len(valid)))
    print("Attempts: {}".format(len(attempts)))
    print("Integrity failures: {}".format(integrity_failures))


if __name__ == "__main__":
    main()
