"""Metrics calculated from actual scenario records and optional attempt logs."""
from __future__ import annotations

import itertools
import json
import logging
import math
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from src.feedback.memory import variable_normalized_distance


LOGGER = logging.getLogger(__name__)


_PRE_COLLISION_METRIC_FIELDS = (
    "min_ttc_s",
    "min_ttc_timestamp_s",
    "min_ttc_metric",
    "min_cut_in_ttc_s",
    "min_cut_in_ttc_timestamp_s",
    "min_distance_m",
    "min_bounding_box_clearance_m",
    "max_lane_deviation_m",
    "max_closing_speed_mps",
    "estimated_reaction_distance_m",
)


def deduplicate_run_rows(frame: pd.DataFrame) -> pd.DataFrame:
    """Collapse exact duplicate run rows and reject conflicting rows by run_id."""
    if "run_id" not in frame.columns or frame.empty:
        return frame.copy().reset_index(drop=True)

    positions_by_run = {}
    for position, value in enumerate(frame["run_id"].tolist()):
        if pd.isna(value) or not str(value).strip():
            continue
        positions_by_run.setdefault(str(value).strip(), []).append(position)

    keep_positions = []
    exact_duplicates = 0
    for run_id, positions in positions_by_run.items():
        group = frame.iloc[positions]
        differing_fields = [
            column
            for column in frame.columns
            if group[column].nunique(dropna=False) > 1
        ]
        if differing_fields:
            raise ValueError(
                "Conflicting result rows for run_id {!r}; differing fields: {}"
                .format(run_id, ", ".join(differing_fields))
            )
        keep_positions.append(positions[0])
        exact_duplicates += len(positions) - 1

    missing_id_positions = [
        position
        for position, value in enumerate(frame["run_id"].tolist())
        if pd.isna(value) or not str(value).strip()
    ]
    keep_positions.extend(missing_id_positions)
    if exact_duplicates:
        LOGGER.warning(
            "Ignored %d exact duplicate result row(s) by run_id",
            exact_duplicates,
        )
    return frame.iloc[sorted(keep_positions)].copy().reset_index(drop=True)


def _finite_number(value: Any) -> Optional[float]:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    try:
        numeric = float(value)
    except (OverflowError, TypeError, ValueError):
        return None
    return numeric if math.isfinite(numeric) else None


def _sample_minimum(
    samples: List[Dict[str, Any]],
    field: str,
    nonnegative: bool = True,
) -> Tuple[Optional[float], Optional[Dict[str, Any]]]:
    candidates = []
    for sample in samples:
        value = _finite_number(sample.get(field))
        if value is None or (nonnegative and value < 0.0):
            continue
        candidates.append((value, sample))
    return min(candidates, key=lambda item: item[0]) if candidates else (None, None)


def _collision_timestamp(
    collision_events: Any,
) -> Optional[float]:
    candidates = []
    if isinstance(collision_events, list):
        for event in collision_events:
            if not isinstance(event, dict):
                continue
            numeric = _finite_number(event.get("timestamp_run_relative_s"))
            if numeric is not None and numeric >= 0.0:
                candidates.append(numeric)
    return min(candidates) if candidates else None


def recompute_run_metrics_from_artifacts(
    frame: pd.DataFrame,
    artifact_root: Path,
) -> pd.DataFrame:
    """Recalculate sample metrics from preserved per-run JSON without editing it."""
    result = deduplicate_run_rows(frame)
    if "run_id" not in result.columns:
        return result

    unavailable = []
    for index, row in result.iterrows():
        run_id = row.get("run_id")
        if pd.isna(run_id) or not str(run_id).strip():
            continue
        experiment_id = row.get("experiment_id")
        run_root = Path(artifact_root)
        if experiment_id is not None and not pd.isna(experiment_id):
            run_root = run_root / str(experiment_id)
        artifact_path = run_root / (str(run_id).strip() + ".json")
        if not artifact_path.is_file():
            if _is_true(row.get("collision", False)):
                for field in _PRE_COLLISION_METRIC_FIELDS:
                    result.at[index, field] = float("nan")
                unavailable.append("{}: missing per-run JSON".format(run_id))
            continue

        with artifact_path.open("r", encoding="utf-8") as handle:
            artifact = json.load(handle)
        if not isinstance(artifact, dict):
            raise ValueError("Per-run artifact is not a JSON object: {}".format(artifact_path))
        verification = artifact.get("verification") or {}
        if not isinstance(verification, dict):
            raise ValueError("Invalid verification record in {}".format(artifact_path))
        simulation = artifact.get("simulation")
        samples = artifact.get("simulation_samples")
        if not isinstance(samples, list) and isinstance(simulation, dict):
            samples = simulation.get("samples")
        if not isinstance(samples, list):
            if _is_true(row.get("collision", verification.get("collision", False))):
                for field in _PRE_COLLISION_METRIC_FIELDS:
                    result.at[index, field] = float("nan")
                unavailable.append("{}: missing sample trace".format(run_id))
            continue
        if any(not isinstance(sample, dict) for sample in samples):
            raise ValueError("Invalid sample record in {}".format(artifact_path))

        collision_events = verification.get("collision_events")
        if (
            not isinstance(collision_events, list) or not collision_events
        ) and isinstance(simulation, dict):
            simulation_events = simulation.get("collision_events")
            if isinstance(simulation_events, list) and simulation_events:
                collision_events = simulation_events
        if not isinstance(collision_events, list):
            collision_events = None

        row_collision = row.get("collision")
        verification_collision = verification.get("collision")
        has_row_collision = row_collision is not None and not pd.isna(row_collision)
        has_verification_collision = verification_collision is not None
        if (
            has_row_collision
            and has_verification_collision
            and _is_true(row_collision) != _is_true(verification_collision)
        ):
            raise ValueError(
                "Conflicting collision flags for run_id {!r} in {}"
                .format(run_id, artifact_path)
            )
        collision = _is_true(
            row_collision if has_row_collision else verification_collision
        )
        if collision_events is not None and bool(collision_events) != collision:
            raise ValueError(
                "Collision flag disagrees with callback records for run_id {!r} "
                "in {}".format(run_id, artifact_path)
            )
        if collision_events is not None:
            result.at[index, "collision_callback_count"] = len(collision_events)
        elif "collision_callback_count" in verification:
            result.at[index, "collision_callback_count"] = verification[
                "collision_callback_count"
            ]

        selected_samples = samples
        if collision:
            timestamp = _collision_timestamp(
                collision_events,
            )
            if timestamp is None:
                for field in _PRE_COLLISION_METRIC_FIELDS:
                    result.at[index, field] = float("nan")
                unavailable.append(
                    "{}: collision timestamp unavailable".format(run_id)
                )
                continue
            selected_samples = []
            for sample in samples:
                sample_time = _finite_number(sample.get("timestamp_s"))
                if sample_time is not None and sample_time < timestamp:
                    selected_samples.append(sample)

        projected_ttc, projected_row = _sample_minimum(
            selected_samples,
            "ttc_s",
        )
        cut_in_ttc, cut_in_row = _sample_minimum(
            selected_samples,
            "cut_in_ttc_s",
        )
        distance, _ = _sample_minimum(selected_samples, "distance_m")
        clearance, _ = _sample_minimum(
            selected_samples,
            "bounding_box_clearance_m",
        )
        result.at[index, "min_ttc_s"] = (
            projected_ttc if projected_ttc is not None else float("nan")
        )
        result.at[index, "min_ttc_timestamp_s"] = (
            projected_row.get("timestamp_s")
            if projected_row is not None
            else float("nan")
        )
        result.at[index, "min_ttc_metric"] = (
            projected_row.get("ttc_metric")
            if projected_row is not None
            else None
        )
        result.at[index, "min_cut_in_ttc_s"] = (
            cut_in_ttc if cut_in_ttc is not None else float("nan")
        )
        result.at[index, "min_cut_in_ttc_timestamp_s"] = (
            cut_in_row.get("timestamp_s")
            if cut_in_row is not None
            else float("nan")
        )
        result.at[index, "min_distance_m"] = (
            distance if distance is not None else float("nan")
        )
        result.at[index, "min_bounding_box_clearance_m"] = (
            clearance if clearance is not None else float("nan")
        )
        for field in ("lane_deviation_m", "closing_speed_mps"):
            maximum = [
                value
                for value in (
                    _finite_number(sample.get(field))
                    for sample in selected_samples
                )
                if value is not None
            ]
            result.at[
                index,
                "max_lane_deviation_m"
                if field == "lane_deviation_m"
                else "max_closing_speed_mps",
            ] = max(maximum) if maximum else float("nan")
        ego_speed = (
            _finite_number(projected_row.get("ego_speed_kmh_actual"))
            if projected_row is not None
            else None
        )
        result.at[index, "estimated_reaction_distance_m"] = (
            ego_speed / 3.6 * projected_ttc
            if ego_speed is not None and projected_ttc is not None
            else float("nan")
        )

    if unavailable:
        LOGGER.warning(
            "Pre-collision metrics unavailable for %d run(s): %s",
            len(unavailable),
            "; ".join(unavailable),
        )
    return result


def summarize(
    frame: pd.DataFrame,
    config: Dict[str, Any],
    attempts: Optional[pd.DataFrame] = None,
    runtimes: Optional[Dict[str, float]] = None,
) -> pd.DataFrame:
    frame = deduplicate_run_rows(frame)
    rows = []
    methods = list(frame["method"].dropna().unique()) if not frame.empty else []
    if attempts is not None and not attempts.empty:
        methods = list(dict.fromkeys(methods + list(attempts["method"].dropna().unique())))
    for method in methods:
        group = frame[frame["method"] == method] if not frame.empty else pd.DataFrame()
        if not group.empty and "simulation_completed" in group:
            completed_mask = group["simulation_completed"].map(_is_true)
            completed_group = group[completed_mask]
        else:
            completed_group = group
        valid = completed_group[completed_group["valid"].map(_is_true)] if not completed_group.empty else completed_group
        attempt_group = (attempts[attempts["method"] == method]
                         if attempts is not None and not attempts.empty else pd.DataFrame())
        requested = len(attempt_group) if not attempt_group.empty else None
        completed = len(completed_group)
        invalid_count = int((~completed_group["valid"].map(_is_true)).sum()) if not completed_group.empty else 0
        critical_count = int((valid["risk_level"] == "CRITICAL").sum()) if not valid.empty else 0
        collision_mask = valid["collision"].map(_is_true) if not valid.empty else pd.Series(dtype=bool)
        run_collision_mask = (
            completed_group["collision"].map(_is_true)
            if not completed_group.empty and "collision" in completed_group
            else pd.Series(dtype=bool)
        )
        callback_counts = pd.to_numeric(
            completed_group.get(
                "collision_callback_count",
                pd.Series(index=completed_group.index, dtype=float),
            ),
            errors="coerce",
        )
        known_callback_counts = callback_counts.dropna()
        callback_count_complete = len(known_callback_counts) == len(completed_group)
        callback_count_observed = int(known_callback_counts.sum())
        ttc_values = pd.to_numeric(valid.get("min_ttc_s", pd.Series(dtype=float)), errors="coerce").replace([float("inf"), -float("inf")], float("nan"))
        finite_ttc_values = ttc_values.dropna()
        cut_in_ttc_values = pd.to_numeric(
            valid.get("min_cut_in_ttc_s", pd.Series(dtype=float)),
            errors="coerce",
        ).replace([float("inf"), -float("inf")], float("nan"))
        finite_cut_in_ttc_values = cut_in_ttc_values.dropna()
        distance_values = pd.to_numeric(valid.get("min_distance_m", pd.Series(dtype=float)), errors="coerce")
        clearance_values = pd.to_numeric(valid.get("min_bounding_box_clearance_m", pd.Series(dtype=float)), errors="coerce").replace([float("inf"), -float("inf")], float("nan")).dropna()
        if not valid.empty:
            critical_count = int(
                (
                    collision_mask
                    | (ttc_values < float(config["safety"]["critical_ttc_threshold_s"]))
                ).sum()
            )
        violation_mask = collision_mask.copy()
        if not valid.empty:
            violation_mask = (
                collision_mask
                | (ttc_values < float(config["safety"]["critical_ttc_threshold_s"]))
                | (distance_values < float(config["safety"]["small_distance_threshold_m"]))
            )
            ttc_critical_mask = ttc_values < float(config["safety"]["critical_ttc_threshold_s"])
            distance_violation_mask = distance_values < float(config["safety"]["small_distance_threshold_m"])
        total_sim_seconds = float(completed_group["wall_clock_time_s"].sum()) if not completed_group.empty and "wall_clock_time_s" in completed_group else float("nan")
        invalid_iteration_ids = set()
        if not attempt_group.empty and "iteration" in attempt_group:
            invalid_iteration_ids.update(
                attempt_group.loc[attempt_group["status"] == "invalid_scenario", "iteration"].astype(str)
            )
        if not completed_group.empty and "iteration" in completed_group:
            invalid_iteration_ids.update(
                completed_group.loc[~completed_group["valid"].map(_is_true), "iteration"].astype(str)
            )
        invalid_attempts = len(invalid_iteration_ids) if invalid_iteration_ids else max(
            invalid_count,
            int((attempt_group["status"] == "invalid_scenario").sum()) if not attempt_group.empty else 0,
        )
        retry_counts = pd.to_numeric(attempt_group.get("llm_retry_count", pd.Series(dtype=float)), errors="coerce").fillna(0)
        generation_times = pd.to_numeric(attempt_group.get("generation_time_s", pd.Series(dtype=float)), errors="coerce")
        generation_observations = generation_times.dropna()
        unique_parameters = (
            group[["ego_speed_kmh", "npc_speed_kmh", "initial_distance_m", "cut_in_time_s", "simulation_duration_s"]]
            .drop_duplicates()
            if not group.empty else pd.DataFrame()
        )
        coverage = parameter_space_coverage(valid, config)
        rows.append({
            "method": method,
            "attempts": requested if requested is not None else float("nan"),
            "requested_attempts": requested if requested is not None else float("nan"),
            "completed_simulations": completed,
            "valid_completed_simulations": len(valid),
            "carla_simulation_completion_rate_pct": (100.0 * completed / requested) if requested else float("nan"),
            "completion_rate_pct": (100.0 * len(valid) / requested) if requested else float("nan"),
            "generation_failures": int((attempt_group["status"] == "generation_failed").sum()) if not attempt_group.empty else float("nan"),
            "simulation_failures": int((attempt_group["status"] == "simulation_failed").sum()) if not attempt_group.empty else float("nan"),
            "failed_simulations": int(attempt_group["status"].isin(["simulation_failed", "simulation_incomplete", "verification_failed", "interrupted"]).sum()) if not attempt_group.empty else float("nan"),
            "invalid_scenarios": invalid_attempts,
            "invalid_scenario_rate_pct": (100.0 * invalid_attempts / requested) if requested else float("nan"),
            "critical_scenarios": critical_count,
            "collision_run_count": int(run_collision_mask.sum()),
            "valid_collision_run_count": int(collision_mask.sum()),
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
            "finite_min_ttc_count": len(finite_ttc_values),
            "finite_min_cut_in_ttc_count": len(finite_cut_in_ttc_values),
            "critical_scenario_rate_pct": (100.0 * critical_count / len(valid)) if len(valid) else float("nan"),
            "collision_rate_pct": (100.0 * collision_mask.mean()) if len(valid) else float("nan"),
            "ttc_critical_event_count": int(ttc_critical_mask.sum()) if len(valid) else 0,
            "ttc_critical_event_rate_pct": (100.0 * ttc_critical_mask.mean()) if len(valid) else float("nan"),
            "minimum_distance_violation_count": int(distance_violation_mask.sum()) if len(valid) else 0,
            "minimum_distance_violation_rate_pct": (100.0 * distance_violation_mask.mean()) if len(valid) else float("nan"),
            "safety_violation_count": int(violation_mask.sum()) if len(valid) else 0,
            "safety_violation_rate_pct": (100.0 * violation_mask.mean()) if len(valid) else float("nan"),
            "near_critical_rate_pct": (100.0 * (valid["risk_level"] == "NEAR_CRITICAL").mean()) if len(valid) else float("nan"),
            "mean_min_ttc_s": finite_ttc_values.mean() if len(finite_ttc_values) else float("nan"),
            "median_min_ttc_s": finite_ttc_values.median() if len(finite_ttc_values) else float("nan"),
            "mean_min_cut_in_ttc_s": finite_cut_in_ttc_values.mean() if len(finite_cut_in_ttc_values) else float("nan"),
            "median_min_cut_in_ttc_s": finite_cut_in_ttc_values.median() if len(finite_cut_in_ttc_values) else float("nan"),
            "mean_min_distance_m": distance_values.mean() if len(valid) else float("nan"),
            "mean_min_bounding_box_clearance_m": clearance_values.mean() if len(clearance_values) else float("nan"),
            "unknown_risk_count": int((valid["risk_level"] == "UNKNOWN").sum()) if len(valid) and "risk_level" in valid else 0,
            "unknown_risk_rate_pct": (100.0 * (valid["risk_level"] == "UNKNOWN").mean()) if len(valid) and "risk_level" in valid else float("nan"),
            "cut_in_completed_count": int(valid["cut_in_completed"].map(_is_true).sum()) if len(valid) and "cut_in_completed" in valid else 0,
            "cut_in_completed_rate_pct": (100.0 * valid["cut_in_completed"].map(_is_true).mean()) if len(valid) and "cut_in_completed" in valid else float("nan"),
            "scenario_validity_rate_pct": (100.0 * len(valid) / completed) if completed else float("nan"),
            "validity_among_completed_pct": (100.0 * len(valid) / completed) if completed else float("nan"),
            "redundancy_rate_pct": (100.0 * group["duplicate_flag"].map(_is_true).mean()) if len(group) else float("nan"),
            "unique_scenario_count": len(unique_parameters),
            "critical_scenarios_per_completed_simulation": critical_count / completed if completed else float("nan"),
            "mean_pairwise_effective_parameter_distance": diversity(valid, config) if len(valid) else 0.0,
            **coverage,
            "mean_simulation_wall_clock_s": completed_group["wall_clock_time_s"].mean() if len(completed_group) and "wall_clock_time_s" in completed_group else float("nan"),
            "average_generation_time_s": float(generation_observations.mean()) if len(generation_observations) else float("nan"),
            "median_generation_time_s": float(generation_observations.median()) if len(generation_observations) else float("nan"),
            "generation_time_std_s": float(generation_observations.std(ddof=1)) if len(generation_observations) >= 2 else float("nan"),
            "generation_time_p95_s": float(generation_observations.quantile(0.95)) if len(generation_observations) else float("nan"),
            "average_simulation_runtime_s": completed_group["wall_clock_time_s"].mean() if len(completed_group) and "wall_clock_time_s" in completed_group else float("nan"),
            "total_simulation_runtime_s": total_sim_seconds,
            "total_experiment_runtime_s": (runtimes or {}).get(method, float("nan")),
            "llm_retry_rate_pct": (100.0 * (retry_counts > 0).mean()) if len(retry_counts) else float("nan"),
            "llm_retry_count": int(retry_counts.sum()) if len(retry_counts) else 0,
            "mean_abs_ego_speed_tracking_error_kmh": (valid["ego_speed_kmh"].astype(float) - valid["mean_ego_speed_actual_kmh"].astype(float)).abs().mean() if len(valid) and {"ego_speed_kmh", "mean_ego_speed_actual_kmh"}.issubset(valid.columns) else float("nan"),
            "mean_abs_npc_speed_tracking_error_kmh": (valid["npc_speed_kmh"].astype(float) - valid["mean_npc_speed_actual_kmh"].astype(float)).abs().mean() if len(valid) and {"npc_speed_kmh", "mean_npc_speed_actual_kmh"}.issubset(valid.columns) else float("nan"),
            "simulation_time_per_critical_scenario_s": (total_sim_seconds / critical_count) if critical_count else float("nan"),
            "fallback_use_rate_pct": (
                100.0 * attempt_group["fallback_used"].map(_is_true).mean()
                if len(attempt_group) and "fallback_used" in attempt_group.columns
                else (100.0 * group["fallback_used"].map(_is_true).mean())
                if len(group) and "fallback_used" in group.columns
                else float("nan")
            ),
        })
    return pd.DataFrame(rows)


def _is_true(value: Any) -> bool:
    return value is True or str(value).strip().lower() in {"true", "1"}


def diversity(frame: pd.DataFrame, config: Dict[str, Any]) -> float:
    """Mean pairwise normalized L1 distance over variable numeric parameters."""
    if frame.empty:
        return 0.0
    required = {"ego_speed_kmh", "npc_speed_kmh", "initial_distance_m", "cut_in_time_s"}
    missing = sorted(required.difference(frame.columns))
    if missing:
        raise ValueError("Diversity calculation requires effective scenario parameters: " + ", ".join(missing))
    records = frame.to_dict("records")
    pairs = list(itertools.combinations(records, 2))
    return sum(variable_normalized_distance(a, b, config) for a, b in pairs) / len(pairs) if pairs else 0.0


def parameter_space_coverage(
    frame: pd.DataFrame, config: Dict[str, Any]
) -> Dict[str, float]:
    """Measure observed marginal numeric span as a percent of each frozen range."""
    bounds = config["scenario"]["bounds"]
    coverage = {}
    for field, interval in bounds.items():
        low, high = (float(value) for value in interval)
        if high <= low:
            continue
        if field not in frame.columns or frame.empty:
            coverage[field + "_range_coverage_pct"] = float("nan")
            continue
        values = pd.to_numeric(frame[field], errors="coerce").dropna()
        coverage[field + "_range_coverage_pct"] = (
            100.0 * float(values.max() - values.min()) / (high - low)
            if len(values) else float("nan")
        )
    available = [value for value in coverage.values() if pd.notna(value)]
    coverage["parameter_space_coverage_pct"] = (
        float(sum(available) / len(available)) if available else float("nan")
    )
    return coverage
