"""Seed-clustered summaries and paired comparisons for experiment results."""
from __future__ import annotations

from itertools import product
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from scipy.stats import rankdata

from src.analysis.metrics import (
    deduplicate_run_rows,
    diversity,
    parameter_space_coverage,
)


METRICS = [
    "critical_scenario_rate_pct",
    "collision_rate_pct",
    "ttc_critical_event_rate_pct",
    "minimum_distance_violation_rate_pct",
    "safety_violation_rate_pct",
    "near_critical_rate_pct",
    "mean_min_ttc_s",
    "mean_min_cut_in_ttc_s",
    "mean_min_distance_m",
    "redundancy_rate_pct",
    "invalid_scenario_rate_pct",
    "parameter_space_diversity",
    "scenario_validity_rate_pct",
    "parameter_space_coverage_pct",
    "carla_simulation_completion_rate_pct",
    "simulation_completion_rate_pct",
    "average_generation_time_s",
    "average_simulation_runtime_s",
    "llm_retry_rate_pct",
    "fallback_use_rate_pct",
]


def _is_true(value: object) -> bool:
    return value is True or str(value).strip().lower() in {"true", "1"}


def _seed_column(frame: pd.DataFrame) -> str:
    return "master_seed" if "master_seed" in frame.columns else "seed"


def seed_level_metrics(
    frame: pd.DataFrame,
    config: Dict[str, object],
    attempts: Optional[pd.DataFrame] = None,
) -> pd.DataFrame:
    """Aggregate scenario rows within each independent master-seed/method cell."""
    if frame.empty:
        return pd.DataFrame()
    frame = deduplicate_run_rows(frame)
    seed_key = _seed_column(frame)
    work = frame.copy()
    work["_seed"] = work[seed_key].astype(str)
    attempt_work = attempts.copy() if attempts is not None else pd.DataFrame()
    if not attempt_work.empty:
        attempt_seed_key = seed_key if seed_key in attempt_work.columns else "seed"
        attempt_work["_seed"] = attempt_work[attempt_seed_key].astype(str)
    rows = []

    for (seed, method), group in work.groupby(["_seed", "method"], sort=True):
        if "simulation_completed" in group:
            completed_mask = group["simulation_completed"].map(_is_true)
            completed = group[completed_mask]
        else:
            completed = group
        valid = completed[completed["valid"].map(_is_true)] if "valid" in completed else completed
        attempt_group = (
            attempt_work[(attempt_work["_seed"] == seed) & (attempt_work["method"] == method)]
            if not attempt_work.empty else pd.DataFrame()
        )
        ttc = pd.to_numeric(valid.get("min_ttc_s", pd.Series(dtype=float)), errors="coerce")
        ttc = ttc.replace([float("inf"), -float("inf")], float("nan")).dropna()
        cut_in_ttc = pd.to_numeric(
            valid.get("min_cut_in_ttc_s", pd.Series(dtype=float)),
            errors="coerce",
        )
        cut_in_ttc = cut_in_ttc.replace(
            [float("inf"), -float("inf")],
            float("nan"),
        ).dropna()
        distance = pd.to_numeric(valid.get("min_distance_m", pd.Series(dtype=float)), errors="coerce")
        collisions = valid["collision"].map(_is_true) if "collision" in valid else pd.Series(dtype=bool)
        run_collisions = (
            completed["collision"].map(_is_true)
            if len(completed) and "collision" in completed
            else pd.Series(dtype=bool)
        )
        callback_counts = pd.to_numeric(
            completed.get(
                "collision_callback_count",
                pd.Series(index=completed.index, dtype=float),
            ),
            errors="coerce",
        )
        known_callback_counts = callback_counts.dropna()
        callback_count_complete = len(known_callback_counts) == len(completed)
        callback_count_observed = int(known_callback_counts.sum())
        violations = collisions.copy()
        if len(valid):
            violations = (
                collisions
                | (ttc.reindex(valid.index) < float(config["safety"]["critical_ttc_threshold_s"]))
                | (distance < float(config["safety"]["small_distance_threshold_m"]))
            )
            critical = collisions | (
                ttc.reindex(valid.index)
                < float(config["safety"]["critical_ttc_threshold_s"])
            )
        else:
            critical = pd.Series(dtype=bool)
        ttc_critical = (
            ttc.reindex(valid.index) < float(config["safety"]["critical_ttc_threshold_s"])
            if len(valid) else pd.Series(dtype=bool)
        )
        distance_violation = (
            distance < float(config["safety"]["small_distance_threshold_m"])
            if len(valid) else pd.Series(dtype=bool)
        )
        if not attempt_group.empty and "generation_time_s" in attempt_group:
            generation_time = pd.to_numeric(attempt_group["generation_time_s"], errors="coerce").dropna()
        else:
            generation_time = pd.Series(dtype=float)
        if not attempt_group.empty and "llm_retry_count" in attempt_group:
            retry_counts = pd.to_numeric(attempt_group["llm_retry_count"], errors="coerce").fillna(0)
            retry_rate = 100.0 * float((retry_counts > 0).mean())
        else:
            retry_rate = float("nan")
        invalid_iterations = set()
        if not attempt_group.empty and "status" in attempt_group:
            invalid_iterations.update(
                attempt_group.loc[
                    attempt_group["status"] == "invalid_scenario", "iteration"
                ].astype(str)
            )
        if len(completed) and "iteration" in completed:
            invalid_iterations.update(
                completed.loc[~completed["valid"].map(_is_true), "iteration"].astype(str)
            )
        if len(completed) and "duplicate_flag" in group:
            redundancy = 100.0 * float(group["duplicate_flag"].map(_is_true).mean())
        else:
            redundancy = float("nan")
        if len(valid):
            parameter_diversity = diversity(valid, config)
            validity = 100.0 * len(valid) / len(completed) if len(completed) else float("nan")
        else:
            parameter_diversity = 0.0
            validity = 0.0 if len(completed) else float("nan")
        coverage = parameter_space_coverage(valid, config)
        attempt_count = len(attempt_group)
        rows.append({
            "master_seed": seed,
            "method": method,
            "attempts": attempt_count,
            "completed_simulations": len(completed),
            "valid_completed_simulations": len(valid),
            "collision_run_count": int(run_collisions.sum()),
            "valid_collision_run_count": int(collisions.sum()),
            "collision_callback_count": (
                callback_count_observed
                if callback_count_complete
                else float("nan")
            ),
            "collision_callback_count_observed": callback_count_observed,
            "collision_callback_count_known_runs": len(known_callback_counts),
            "collision_callback_count_complete": callback_count_complete,
            "collision_episode_count": float("nan"),
            "collision_episode_count_status": "not_calculated_no_episode_grouping_rule",
            "finite_min_ttc_count": len(ttc),
            "finite_min_cut_in_ttc_count": len(cut_in_ttc),
            "critical_scenario_rate_pct": 100.0 * float(critical.mean()) if len(valid) else float("nan"),
            "collision_rate_pct": 100.0 * float(collisions.mean()) if len(valid) else float("nan"),
            "ttc_critical_event_rate_pct": 100.0 * float(ttc_critical.mean()) if len(valid) else float("nan"),
            "minimum_distance_violation_rate_pct": 100.0 * float(distance_violation.mean()) if len(valid) else float("nan"),
            "safety_violation_rate_pct": 100.0 * float(violations.mean()) if len(valid) else float("nan"),
            "near_critical_rate_pct": (
                100.0 * float((valid["risk_level"] == "NEAR_CRITICAL").mean())
                if len(valid) and "risk_level" in valid else float("nan")
            ),
            "mean_min_ttc_s": float(ttc.mean()) if len(ttc) else float("nan"),
            "mean_min_cut_in_ttc_s": (
                float(cut_in_ttc.mean()) if len(cut_in_ttc) else float("nan")
            ),
            "mean_min_distance_m": float(distance.mean()) if len(valid) else float("nan"),
            "redundancy_rate_pct": redundancy,
            "invalid_scenario_rate_pct": (
                100.0 * len(invalid_iterations) / attempt_count if attempt_count else float("nan")
            ),
            "parameter_space_diversity": parameter_diversity,
            **coverage,
            "scenario_validity_rate_pct": validity,
            "simulation_completion_rate_pct": 100.0 * len(valid) / attempt_count if attempt_count else float("nan"),
            "carla_simulation_completion_rate_pct": 100.0 * len(completed) / attempt_count if attempt_count else float("nan"),
            "average_generation_time_s": float(generation_time.mean()) if len(generation_time) else float("nan"),
            "median_generation_time_s": float(generation_time.median()) if len(generation_time) else float("nan"),
            "generation_time_std_s": float(generation_time.std(ddof=1)) if len(generation_time) >= 2 else float("nan"),
            "generation_time_p95_s": float(generation_time.quantile(0.95)) if len(generation_time) else float("nan"),
            "average_simulation_runtime_s": float(pd.to_numeric(completed.get("wall_clock_time_s", pd.Series(dtype=float)), errors="coerce").mean()) if len(completed) else float("nan"),
            "llm_retry_rate_pct": retry_rate,
            "fallback_use_rate_pct": (
                100.0 * float(attempt_group["fallback_used"].map(_is_true).mean())
                if len(attempt_group) and "fallback_used" in attempt_group
                else 100.0 * float(group["fallback_used"].map(_is_true).mean())
                if len(group) and "fallback_used" in group
                else float("nan")
            ),
        })
    return pd.DataFrame(rows)


def bootstrap_ci(values: List[float], seed: int = 42, samples: int = 4000) -> Tuple[float, float]:
    if len(values) < 2:
        return (float("nan"), float("nan"))
    rng = np.random.default_rng(seed)
    values_array = np.asarray(values, dtype=float)
    draws = rng.choice(values_array, size=(samples, len(values_array)), replace=True).mean(axis=1)
    return tuple(float(value) for value in np.quantile(draws, [0.025, 0.975]))


def summarize_seed_metrics(seed_frame: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for method, group in seed_frame.groupby("method", sort=True):
        for metric in METRICS:
            values = pd.to_numeric(group[metric], errors="coerce").dropna().tolist()
            ci_low, ci_high = bootstrap_ci(values, seed=42 + len(rows))
            rows.append({
                "method": method,
                "metric": metric,
                "n_independent_seeds": len(values),
                "mean": float(np.mean(values)) if values else float("nan"),
                "median": float(np.median(values)) if values else float("nan"),
                "standard_deviation": float(np.std(values, ddof=1)) if len(values) >= 2 else float("nan"),
                "ci_95_low": ci_low,
                "ci_95_high": ci_high,
            })
    return pd.DataFrame(rows)


def _holm_adjust(p_values: List[float]) -> List[float]:
    if not p_values:
        return []
    order = np.argsort(p_values)
    adjusted = [0.0] * len(p_values)
    running = 0.0
    for rank, index in enumerate(order):
        running = max(running, min(1.0, (len(p_values) - rank) * float(p_values[index])))
        adjusted[int(index)] = running
    return adjusted


def _exact_signed_rank_p_value(differences: np.ndarray) -> float:
    nonzero = differences[differences != 0.0]
    ranks = rankdata(np.abs(nonzero))
    rank_sum = float(ranks.sum())
    observed_positive = float(ranks[nonzero > 0.0].sum())
    observed_statistic = min(observed_positive, rank_sum - observed_positive)
    extreme = 0
    assignments = 0
    for signs in product((False, True), repeat=len(nonzero)):
        positive_sum = float(sum(rank for rank, positive in zip(ranks, signs) if positive))
        statistic = min(positive_sum, rank_sum - positive_sum)
        if statistic <= observed_statistic + 1e-12:
            extreme += 1
        assignments += 1
    return extreme / assignments if assignments else float("nan")


def compare_seed_metrics(
    seed_frame: pd.DataFrame,
    proposed: str = "proposed",
    baselines: Optional[List[str]] = None,
) -> pd.DataFrame:
    """Compare seed-level means with exact paired signed-rank tests and seed bootstrap CIs."""

    if seed_frame.empty or proposed not in set(seed_frame["method"]):
        return pd.DataFrame()
    available = list(seed_frame["method"].dropna().unique())
    baselines = baselines or [method for method in available if method != proposed]
    rows = []
    for metric_index, metric in enumerate(METRICS):
        metric_rows = []
        for baseline in baselines:
            left = seed_frame[seed_frame["method"] == proposed].set_index("master_seed")[metric]
            right = seed_frame[seed_frame["method"] == baseline].set_index("master_seed")[metric]
            paired = pd.concat([left.rename("proposed"), right.rename("baseline")], axis=1).dropna()
            differences = (paired["proposed"] - paired["baseline"]).to_numpy(dtype=float)
            count = len(differences)
            status = "insufficient_independent_seeds"
            p_value = float("nan")
            effect = float("nan")
            ci_low, ci_high = bootstrap_ci(differences.tolist(), seed=42 + metric_index)
            if count >= 3:
                status = "paired_seed_level_exploratory"
                if np.allclose(differences, 0.0):
                    p_value = 1.0
                    effect = 0.0
                else:
                    p_value = _exact_signed_rank_p_value(differences)
                    nonzero = differences[differences != 0.0]
                    ranks = rankdata(np.abs(nonzero))
                    positive = float(ranks[nonzero > 0].sum())
                    negative = float(ranks[nonzero < 0].sum())
                    effect = (positive - negative) / (positive + negative) if positive + negative else 0.0
            metric_rows.append({
                "proposed_method": proposed,
                "baseline_method": baseline,
                "metric": metric,
                "n_paired_seeds": count,
                "proposed_mean": float(paired["proposed"].mean()) if count else float("nan"),
                "baseline_mean": float(paired["baseline"].mean()) if count else float("nan"),
                "mean_difference_proposed_minus_baseline": float(np.mean(differences)) if count else float("nan"),
                "median_paired_difference": float(np.median(differences)) if count else float("nan"),
                "paired_difference_sd": float(np.std(differences, ddof=1)) if count >= 2 else float("nan"),
                "paired_difference_ci_95_low": ci_low,
                "paired_difference_ci_95_high": ci_high,
                "paired_rank_biserial_effect": effect,
                "test": "two-sided paired Wilcoxon signed-rank on seed-level means",
                "status": status,
                "p_value": p_value,
            })
        finite = [index for index, row in enumerate(metric_rows) if np.isfinite(row["p_value"])]
        adjusted = _holm_adjust([metric_rows[index]["p_value"] for index in finite])
        for index, value in zip(finite, adjusted):
            metric_rows[index]["p_value_holm_within_metric"] = value
            metric_rows[index]["significant_holm_p_lt_0_05"] = bool(value < 0.05)
        for row in metric_rows:
            row.setdefault("p_value_holm_within_metric", float("nan"))
            row.setdefault("significant_holm_p_lt_0_05", False)
        rows.extend(metric_rows)
    return pd.DataFrame(rows)


def compare_methods(
    frame: pd.DataFrame,
    attempts: Optional[pd.DataFrame] = None,
    config: Optional[Dict[str, object]] = None,
) -> pd.DataFrame:
    """Convenience wrapper returning paired seed-level comparisons."""
    if config is None:
        from src.config_loader import load_config
        config = load_config()
    return compare_seed_metrics(seed_level_metrics(frame, config, attempts))
