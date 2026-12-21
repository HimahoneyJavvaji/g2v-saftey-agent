"""Rebuild final evidence tables from immutable experiment snapshots."""
from __future__ import print_function

import csv
import hashlib
import itertools
import json
import math
import random
import statistics
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from src.scenario.feasibility import evaluate_cut_in_feasibility


EVIDENCE = Path(__file__).resolve().parent
SEEDS = (9501, 9502, 9503, 9504, 9505)
BASELINES = ("random", "search_only", "llm_only", "scenic_dsl", "chatscene")
METHODS = BASELINES + ("proposed_g2v_v4_1",)
PARAMETERS = (
    ("ego_speed_kmh", 20.0, 60.0),
    ("npc_speed_kmh", 15.0, 60.0),
    ("initial_distance_m", 5.0, 40.0),
    ("cut_in_time_s", 2.0, 8.0),
)
TARGET = 3


def truth(value):
    return value is True or str(value).strip().lower() in ("true", "1")


def number(value):
    if isinstance(value, bool) or value is None or value == "":
        return None
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return result if math.isfinite(result) else None


def read_csv(path):
    if not path.is_file():
        return []
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def read_jsonl(path):
    if not path.is_file():
        return []
    with path.open("r", encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def write_csv(name, rows, columns):
    path = EVIDENCE / name
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def finite_values(records, key):
    return [value for value in (number(row.get(key)) for row in records) if value is not None]


def mean_or_none(values):
    return statistics.mean(values) if values else None


def median_or_none(values):
    return statistics.median(values) if values else None


def rate(count, denominator):
    return 100.0 * count / denominator if denominator else None


def load_runs_and_attempts():
    runs = {(seed, method): [] for seed in SEEDS for method in METHODS}
    attempts = {(seed, method): [] for seed in SEEDS for method in METHODS}
    generation_events = {(seed, method): [] for seed in SEEDS for method in METHODS}

    baseline_root = EVIDENCE / "raw_final_baselines"
    for seed in SEEDS:
        experiment = baseline_root / ("final_v41_repair_seed_%d" % seed)
        for row in read_csv(experiment / "results.csv"):
            method = row.get("method")
            if method in BASELINES:
                row["_valid_completed"] = truth(row.get("valid")) and truth(
                    row.get("simulation_completed")
                )
                runs[(seed, method)].append(row)
        for row in read_csv(experiment / "attempts.csv"):
            method = row.get("method")
            if method in BASELINES:
                attempts[(seed, method)].append(row)

    g2v_root = EVIDENCE / "raw_final_g2v_v4_1"
    for seed in SEEDS:
        experiment = g2v_root / ("g2v_v4_1_repair_seed_%d" % seed)
        event_rows = read_jsonl(experiment / "attempts.jsonl")
        starts = [row for row in event_rows if row.get("event") == "attempt"]
        results = [row for row in event_rows if row.get("event") == "attempt_result"]
        attempts[(seed, "proposed_g2v_v4_1")].extend(starts)
        for row in results:
            verification = (
                row.get("verification")
                or row.get("safety_measurements")
                or {}
            )
            candidate = row.get("selected_candidate") or {}
            raw = row.get("raw_simulation") or {}
            normalized = dict(candidate)
            normalized.update(verification)
            for key, value in (row.get("safety_measurements") or {}).items():
                normalized.setdefault(key, value)
            normalized.update({
                "_valid_completed": (
                    row.get("verification_valid") is True
                    and row.get("simulation_completed") is True
                ),
                "_attempt_status": row.get("status"),
                "_scenario_id": (
                    row.get("selected_candidate_id")
                    or candidate.get("scenario_id")
                ),
                "_wall_clock_time_s": raw.get("wall_clock_time_s"),
                "_run_seed": row.get("run_seed"),
                "_attempt_index": row.get("attempt_index"),
                "attempt_index": row.get("attempt_index"),
                "simulation_completed": row.get("simulation_completed"),
                "verification_valid": row.get("verification_valid"),
                "maneuver_status": row.get("maneuver_status"),
                "cut_in_completed": row.get("maneuver_completed"),
                "_generation_counts": row.get("generation_counts") or {},
            })
            runs[(seed, "proposed_g2v_v4_1")].append(normalized)
        for start in starts:
            relative = start.get("generation_trace_path")
            trace = read_jsonl(experiment / relative) if relative else []
            for row in trace:
                row["_attempt_index"] = start.get("attempt_index")
            generation_events[(seed, "proposed_g2v_v4_1")].extend(trace)

    return runs, attempts, generation_events


def safety_rows(runs, attempts, generation_events):
    rows = []
    for seed in SEEDS:
        for method in METHODS:
            complete = [
                row for row in runs[(seed, method)] if row.get("_valid_completed")
            ]
            ttc = finite_values(complete, "min_ttc_s")
            distance = finite_values(complete, "min_distance_m")
            cut_in_ttc = finite_values(complete, "min_cut_in_ttc_s")
            closing = finite_values(complete, "max_closing_speed_mps")
            reaction = finite_values(complete, "estimated_reaction_distance_m")
            projection = finite_values(complete, "min_bounding_box_clearance_m")
            feasibility_evaluations = [
                evaluate_cut_in_feasibility(row) for row in complete
            ]
            feasibility_assessed = [
                result for result in feasibility_evaluations
                if number(result.get("predicted_gap_at_cut_in_m")) is not None
            ]
            feasibility_violations = sum(
                not result["feasible"] for result in feasibility_assessed
            )
            collisions = sum(truth(row.get("collision")) for row in complete)
            ttc_below_1 = sum(value < 1.0 for value in ttc)
            ttc_below_2 = sum(value < 2.0 for value in ttc)
            distance_violations = sum(value < 8.0 for value in distance)
            ttc_evaluable = sum(
                number(row.get("min_ttc_s")) is not None
                or str(row.get("ttc_status", "")).lower()
                in ("non_closing", "outside_lateral_corridor", "no_predicted_conflict")
                for row in complete
            )
            safety_evaluable = sum(
                number(row.get("min_distance_m")) is not None
                and (
                    number(row.get("min_ttc_s")) is not None
                    or str(row.get("ttc_status", "")).lower()
                    in (
                        "non_closing",
                        "outside_lateral_corridor",
                        "no_predicted_conflict",
                    )
                )
                and row.get("collision") is not None
                for row in complete
            )
            critical = sum(
                truth(row.get("collision"))
                or (
                    number(row.get("min_ttc_s")) is not None
                    and number(row.get("min_ttc_s")) < 1.0
                )
                for row in complete
            )
            combined = sum(
                truth(row.get("collision"))
                or (
                    number(row.get("min_ttc_s")) is not None
                    and number(row.get("min_ttc_s")) < 1.0
                )
                or (
                    number(row.get("min_distance_m")) is not None
                    and number(row.get("min_distance_m")) < 8.0
                )
                for row in complete
            )
            incomplete_maneuvers = sum(
                not truth(row.get("cut_in_completed"))
                and str(row.get("maneuver_status", "")).lower()
                not in ("completed", "success")
                for row in complete
            )
            if method == "proposed_g2v_v4_1":
                trace = generation_events[(seed, method)]
                feasibility = sum(
                    row.get("validation_category")
                    == "joint_kinematic_feasibility_failure"
                    for row in trace
                )
                feasibility_denominator = sum(
                    row.get("response_received") is True for row in trace
                )
            else:
                feasibility = None
                feasibility_denominator = None
            rows.append({
                "seed": seed,
                "method": method,
                "valid_completed": len(complete),
                "collision_count": collisions,
                "collision_rate_pct": rate(collisions, len(complete)),
                "critical_discovery_count": critical,
                "critical_discovery_rate_pct": rate(critical, len(complete)),
                "finite_min_ttc_count": len(ttc),
                "min_ttc_unavailable_count": len(complete) - len(ttc),
                "ttc_evaluable_count": ttc_evaluable,
                "minimum_ttc_s": min(ttc) if ttc else None,
                "mean_finite_min_ttc_s": mean_or_none(ttc),
                "median_finite_min_ttc_s": median_or_none(ttc),
                "ttc_below_1_count": ttc_below_1,
                "ttc_below_1_rate_pct_of_finite_ttc": rate(ttc_below_1, len(ttc)),
                "ttc_below_2_count": ttc_below_2,
                "ttc_below_2_rate_pct_of_finite_ttc": rate(ttc_below_2, len(ttc)),
                "finite_min_distance_count": len(distance),
                "minimum_center_distance_m": min(distance) if distance else None,
                "mean_minimum_center_distance_m": mean_or_none(distance),
                "median_minimum_center_distance_m": median_or_none(distance),
                "center_distance_below_8_count": distance_violations,
                "center_distance_violation_rate_pct": rate(
                    distance_violations, len(distance)
                ),
                "minimum_distance_unavailable_count": len(complete) - len(distance),
                "finite_cut_in_ttc_count": len(cut_in_ttc),
                "cut_in_ttc_unavailable_count": len(complete) - len(cut_in_ttc),
                "minimum_cut_in_ttc_s": min(cut_in_ttc) if cut_in_ttc else None,
                "incomplete_maneuver_count": incomplete_maneuvers,
                "finite_closing_speed_count": len(closing),
                "mean_max_closing_speed_mps": mean_or_none(closing),
                "finite_reaction_distance_count": len(reaction),
                "mean_derived_reaction_distance_m": mean_or_none(reaction),
                "finite_projection_gap_count": len(projection),
                "minimum_bounding_box_projection_gap_m": (
                    min(projection) if projection else None
                ),
                "mean_bounding_box_projection_gap_m": mean_or_none(projection),
                "safety_violation_count": combined,
                "safety_evaluable_count": safety_evaluable,
                "safety_unevaluable_count": len(complete) - safety_evaluable,
                "safety_violation_rate_pct": rate(combined, safety_evaluable),
                "derived_safety_pass_count": safety_evaluable - combined,
                "feasibility_violation_count": feasibility_violations,
                "feasibility_evaluable_count": len(feasibility_assessed),
                "feasibility_unevaluable_count": (
                    len(complete) - len(feasibility_assessed)
                ),
                "feasibility_violation_rate_pct": rate(
                    feasibility_violations, len(feasibility_assessed)
                ),
                "feasibility_rejection_count": feasibility,
                "feasibility_rejection_denominator_responses": feasibility_denominator,
            })
    return rows


def reliability_rows(runs, attempts, generation_events):
    rows = []
    failure_rows = []
    for seed in SEEDS:
        for method in METHODS:
            started = attempts[(seed, method)]
            result_records = runs[(seed, method)]
            complete = [row for row in result_records if row.get("_valid_completed")]
            if method == "proposed_g2v_v4_1":
                trace = generation_events[(seed, method)]
                requests = [row for row in trace if row.get("event") == "request_started"]
                rejected = [
                    row for row in trace
                    if row.get("status") == "rejected"
                    and row.get("response_received") is True
                ]
                retries = sum(
                    (number(row.get("retry_index")) or 0) > 0
                    for row in requests
                )
                schema_rejections = sum(
                    "schema" in str(row.get("validation_category", ""))
                    for row in rejected
                )
                feasibility_rejections = sum(
                    row.get("validation_category")
                    == "joint_kinematic_feasibility_failure"
                    for row in rejected
                )
                generation_failures = sum(
                    row.get("_attempt_status") == "generation_failed"
                    for row in result_records
                )
                simulator_failures = sum(
                    row.get("_attempt_status") == "simulation_failed"
                    for row in result_records
                )
                recorded_results = {
                    row.get("attempt_index") for row in result_records
                }
                unresolved = sum(
                    row.get("attempt_index") not in recorded_results
                    for row in started
                )
                terminal_interruptions = sum(
                    row.get("_attempt_status") == "interrupted"
                    for row in result_records
                )
                interrupted = unresolved + terminal_interruptions
                generation_times = [
                    value for value in (
                        number(row.get("generation_duration_s"))
                        for row in trace
                    ) if value is not None
                ]
                response_rejections = len(rejected)
                request_count = len(requests)
                feasibility_rejection_count = feasibility_rejections
                request_failures = sum(
                    row.get("event") in ("request_failed", "request_error")
                    or row.get("status") in ("request_failed", "request_error")
                    for row in trace
                )
                response_count = sum(
                    row.get("response_received") is True for row in trace
                )
                for event in rejected:
                    failure_rows.append({
                        "seed": seed,
                        "method": method,
                        "attempt_index": event.get("_attempt_index"),
                        "event_type": "proposal_rejected",
                        "category": event.get("validation_category"),
                        "reason": event.get("validation_reason") or event.get("rejection_reason"),
                        "retry_index": event.get("retry_index"),
                    })
                for request in requests:
                    if (number(request.get("retry_index")) or 0) > 0:
                        failure_rows.append({
                            "seed": seed,
                            "method": method,
                            "attempt_index": request.get("_attempt_index"),
                            "event_type": "retry_request",
                            "category": "bounded_generation_retry",
                            "reason": request.get("request_id"),
                            "retry_index": request.get("retry_index"),
                        })
                for result in result_records:
                    if result.get("_attempt_status") == "interrupted":
                            failure_rows.append({
                                "seed": seed,
                                "method": method,
                                "attempt_index": result.get("_attempt_index"),
                                "event_type": "attempt_interrupted",
                                "category": result.get("failure_category"),
                                "reason": result.get("failure_reason"),
                                "retry_index": "",
                            })
            else:
                trace = []
                statuses = [str(row.get("status", "")) for row in started]
                generation_failures = sum(status == "generation_failed" for status in statuses)
                simulator_failures = sum(
                    status in ("simulation_failed", "carla_failed")
                    for status in statuses
                )
                interrupted = sum(
                    status in ("interrupted", "started") for status in statuses
                )
                retries = sum(
                    int(number(row.get("llm_retry_count")) or 0) for row in started
                )
                generation_times = [
                    value for value in (
                        number(row.get("generation_time_s")) for row in started
                    ) if value is not None
                ]
                response_rejections = None
                schema_rejections = None
                feasibility_rejection_count = None
                request_count = None
                request_failures = None
                response_count = None
                for attempt in started:
                    if str(attempt.get("status", "")) != "completed":
                        failure_rows.append({
                            "seed": seed,
                            "method": method,
                            "attempt_index": attempt.get("iteration"),
                            "event_type": "attempt_failure",
                            "category": attempt.get("failure_category"),
                            "reason": attempt.get("failure_reason") or attempt.get("error"),
                            "retry_index": attempt.get("llm_retry_count"),
                        })
            simulation_time_records = [
                row for row in result_records
                if (
                    row.get("simulation_completed") is True
                    if method == "proposed_g2v_v4_1"
                    else truth(row.get("simulation_completed"))
                )
            ]
            simulation_times = [
                value for value in (
                    number(
                        row.get("_wall_clock_time_s")
                        if method == "proposed_g2v_v4_1"
                        else row.get("wall_clock_time_s")
                    ) for row in simulation_time_records
                ) if value is not None
            ]
            attempt_count = len(started)
            rows.append({
                "seed": seed,
                "method": method,
                "target_valid_completed": TARGET,
                "started_attempts": attempt_count,
                "valid_completed": len(complete),
                "target_progress_rate_pct": rate(len(complete), TARGET),
                "target_reached": len(complete) >= TARGET,
                "valid_completion_yield_pct": rate(len(complete), attempt_count),
                "generation_failure_count": generation_failures,
                "generation_failure_rate_pct": rate(generation_failures, attempt_count),
                "schema_rejection_count": schema_rejections,
                "feasibility_rejection_count": feasibility_rejection_count,
                "rejected_model_response_count": response_rejections,
                "retry_request_count": retries,
                "llm_request_count": request_count,
                "llm_response_count": response_count,
                "llm_request_failure_count": request_failures,
                "simulator_failure_records": simulator_failures,
                "unresolved_or_interrupted_attempt_count": interrupted,
                "mean_generation_time_s": mean_or_none(generation_times),
                "mean_simulation_execution_time_s": mean_or_none(simulation_times),
                "carla_completed_valid_scenarios": len(complete),
                "scenario_validity_rate_pct": rate(
                    len(complete),
                    sum(
                        truth(row.get("simulation_completed"))
                        if method != "proposed_g2v_v4_1"
                        else row.get("simulation_completed") is True
                        for row in result_records
                    ),
                ),
            })
            if (
                method == "proposed_g2v_v4_1"
                and interrupted
            ):
                failure_rows.append({
                    "seed": seed,
                    "method": method,
                    "attempt_index": "unmatched_started_attempt",
                    "event_type": "carla_execution_interrupted",
                    "category": "streaming_connection_refused_and_actor_destroy_timeout",
                    "reason": (
                        "Runtime log records repeated CARLA streaming connection "
                        "refusals and actor 252 destroy timeout; no attempt_result."
                    ),
                    "retry_index": "",
                })
    return rows, failure_rows


def diversity_rows(runs):
    rows = []
    for seed in SEEDS:
        for method in METHODS:
            complete = [
                row for row in runs[(seed, method)] if row.get("_valid_completed")
            ]
            ids = [
                row.get("_scenario_id") if method == "proposed_g2v_v4_1"
                else row.get("scenario_id")
                for row in complete
            ]
            unique = len(set(value for value in ids if value))
            pairs = []
            for left_index in range(len(complete)):
                for right_index in range(left_index + 1, len(complete)):
                    distances = []
                    for key, low, high in PARAMETERS:
                        left = number(complete[left_index].get(key))
                        right = number(complete[right_index].get(key))
                        if left is not None and right is not None:
                            distances.append(abs(left - right) / (high - low))
                    if len(distances) == len(PARAMETERS):
                        pairs.append(sum(distances) / len(PARAMETERS))
            parameter_data = {}
            for key, _, _ in PARAMETERS:
                values = finite_values(complete, key)
                parameter_data[key + "_sample_count"] = len(values)
                parameter_data[key + "_min"] = min(values) if values else None
                parameter_data[key + "_max"] = max(values) if values else None
                parameter_data[key + "_mean"] = mean_or_none(values)
            coverages = []
            for key, low, high in PARAMETERS:
                values = finite_values(complete, key)
                if values:
                    coverages.append((max(values) - min(values)) / (high - low))
            rows.append({
                "seed": seed,
                "method": method,
                "valid_completed_scenario_count": len(complete),
                "unique_scenario_count": unique,
                "duplicate_count": len(complete) - unique,
                "redundancy_rate_pct": rate(len(complete) - unique, len(complete)),
                "mean_pairwise_normalized_l1_parameter_distance": (
                    mean_or_none(pairs)
                ),
                "pairwise_comparison_count": len(pairs),
                "mean_marginal_parameter_range_coverage_pct": (
                    100.0 * mean_or_none(coverages) if coverages else None
                ),
                **parameter_data
            })
    return rows


def method_rows(seed_results, safety, reliability):
    rows = []
    for method in METHODS:
        m_seed = [row for row in seed_results if row["method"] == method]
        m_safety = [row for row in safety if row["method"] == method]
        m_rel = [row for row in reliability if row["method"] == method]
        completed = sum(int(row["valid_completed"]) for row in m_seed)
        attempts = sum(int(row["started_attempts"]) for row in m_seed)
        collisions = sum(int(row["collision_count"]) for row in m_safety)
        critical = sum(int(row["critical_discovery_count"]) for row in m_safety)
        finite_ttc = [
            row for row in m_safety if row["mean_finite_min_ttc_s"] is not None
        ]
        ttc_values = []
        for seed in SEEDS:
            runs_here = []
            # Seed-level means are equally weighted below; pooled TTC values are
            # not reconstructed from rounded summaries.
            matching = next(
                row for row in m_safety
                if row["seed"] == seed and row["method"] == method
            )
            if matching["mean_finite_min_ttc_s"] is not None:
                ttc_values.extend(
                    [matching["mean_finite_min_ttc_s"]]
                    * int(matching["finite_min_ttc_count"])
                )
        rows.append({
            "method": method,
            "pre_registered_seeds": len(SEEDS),
            "seeds_with_attempts": sum(
                int(row["started_attempts"]) > 0 for row in m_seed
            ),
            "seed_cells_at_target": sum(
                int(row["valid_completed"]) >= TARGET for row in m_seed
            ),
            "planned_valid_completion_target": TARGET * len(SEEDS),
            "valid_completed_count": completed,
            "target_completion_rate_pct": rate(completed, TARGET * len(SEEDS)),
            "started_attempt_count": attempts,
            "valid_completion_yield_pct": rate(completed, attempts),
            "generation_failure_count": sum(
                int(row["generation_failure_count"]) for row in m_rel
            ),
            "unresolved_or_interrupted_attempt_count": sum(
                int(row["unresolved_or_interrupted_attempt_count"]) for row in m_rel
            ),
            "collision_count": collisions,
            "collision_rate_pct_of_valid_completions": rate(collisions, completed),
            "critical_discovery_count": critical,
            "critical_discovery_rate_pct": rate(critical, completed),
            "feasibility_violation_count": sum(
                int(row["feasibility_violation_count"]) for row in m_safety
            ),
            "feasibility_evaluable_count": sum(
                int(row["feasibility_evaluable_count"]) for row in m_safety
            ),
            "feasibility_violation_rate_pct": rate(
                sum(int(row["feasibility_violation_count"]) for row in m_safety),
                sum(int(row["feasibility_evaluable_count"]) for row in m_safety),
            ),
            "finite_min_ttc_observations": sum(
                int(row["finite_min_ttc_count"]) for row in m_safety
            ),
            "mean_finite_min_ttc_s_pooled_observations": mean_or_none(ttc_values),
            "all_five_seed_target_met": completed == TARGET * len(SEEDS),
            "final_claim_status": (
                "ALL_FIVE_SEED_TARGETS_MET"
                if completed == TARGET * len(SEEDS)
                else "TARGET_SHORTFALL"
            ),
        })
    return rows


def statistical_rows(safety, reliability, diversity):
    rows = []
    metric_sources = (
        (safety, "collision_count"),
        (safety, "collision_rate_pct"),
        (safety, "critical_discovery_count"),
        (safety, "critical_discovery_rate_pct"),
        (safety, "finite_min_ttc_count"),
        (safety, "minimum_ttc_s"),
        (safety, "feasibility_violation_rate_pct"),
        (safety, "mean_finite_min_ttc_s"),
        (safety, "median_finite_min_ttc_s"),
        (safety, "ttc_below_1_count"),
        (safety, "ttc_below_1_rate_pct_of_finite_ttc"),
        (safety, "ttc_below_2_count"),
        (safety, "ttc_below_2_rate_pct_of_finite_ttc"),
        (safety, "minimum_center_distance_m"),
        (safety, "center_distance_violation_rate_pct"),
        (safety, "mean_minimum_center_distance_m"),
        (safety, "median_minimum_center_distance_m"),
        (safety, "center_distance_below_8_count"),
        (safety, "finite_cut_in_ttc_count"),
        (safety, "minimum_cut_in_ttc_s"),
        (safety, "incomplete_maneuver_count"),
        (safety, "mean_max_closing_speed_mps"),
        (safety, "mean_derived_reaction_distance_m"),
        (safety, "minimum_bounding_box_projection_gap_m"),
        (safety, "mean_bounding_box_projection_gap_m"),
        (safety, "safety_violation_count"),
        (safety, "safety_violation_rate_pct"),
        (safety, "derived_safety_pass_count"),
        (reliability, "started_attempts"),
        (reliability, "target_progress_rate_pct"),
        (reliability, "valid_completion_yield_pct"),
        (reliability, "generation_failure_count"),
        (reliability, "generation_failure_rate_pct"),
        (reliability, "schema_rejection_count"),
        (reliability, "feasibility_rejection_count"),
        (reliability, "rejected_model_response_count"),
        (reliability, "retry_request_count"),
        (reliability, "llm_request_count"),
        (reliability, "llm_response_count"),
        (reliability, "llm_request_failure_count"),
        (reliability, "simulator_failure_records"),
        (reliability, "unresolved_or_interrupted_attempt_count"),
        (reliability, "mean_generation_time_s"),
        (reliability, "mean_simulation_execution_time_s"),
        (reliability, "scenario_validity_rate_pct"),
        (diversity, "unique_scenario_count"),
        (diversity, "duplicate_count"),
        (diversity, "pairwise_comparison_count"),
        (diversity, "mean_pairwise_normalized_l1_parameter_distance"),
        (diversity, "mean_marginal_parameter_range_coverage_pct"),
        (diversity, "redundancy_rate_pct"),
    )
    for parameter, _, _ in PARAMETERS:
        metric_sources += (
            (diversity, parameter + "_min"),
            (diversity, parameter + "_max"),
            (diversity, parameter + "_mean"),
        )
    for baseline in BASELINES:
        for source_rows, metric in metric_sources:
            pairs = []
            for seed in SEEDS:
                proposed = next(
                    row for row in source_rows
                    if row["seed"] == seed and row["method"] == "proposed_g2v_v4_1"
                )
                comparator = next(
                    row for row in source_rows
                    if row["seed"] == seed and row["method"] == baseline
                )
                left = number(proposed.get(metric))
                right = number(comparator.get(metric))
                if left is not None and right is not None:
                    pairs.append((seed, left - right))
            differences = [difference for _, difference in pairs]
            nonzero = [difference for difference in differences if difference != 0.0]
            if nonzero:
                ranks = []
                ordered = sorted((abs(value), index) for index, value in enumerate(nonzero))
                cursor = 0
                while cursor < len(ordered):
                    end = cursor + 1
                    while end < len(ordered) and ordered[end][0] == ordered[cursor][0]:
                        end += 1
                    average_rank = (cursor + 1 + end) / 2.0
                    ranks.extend((index, average_rank) for _, index in ordered[cursor:end])
                    cursor = end
                rank_by_index = dict(ranks)
                positive_rank_sum = sum(
                    rank_by_index[index]
                    for index, value in enumerate(nonzero) if value > 0
                )
                negative_rank_sum = sum(
                    rank_by_index[index]
                    for index, value in enumerate(nonzero) if value < 0
                )
                observed = abs(positive_rank_sum - negative_rank_sum)
                rank_total = positive_rank_sum + negative_rank_sum
                signed_sums = []
                rank_values = [rank_by_index[index] for index in range(len(nonzero))]
                for signs in itertools.product((-1.0, 1.0), repeat=len(nonzero)):
                    signed_sums.append(abs(sum(
                        sign * rank for sign, rank in zip(signs, rank_values)
                    )))
                p_value = sum(value >= observed for value in signed_sums) / float(
                    len(signed_sums)
                )
                rank_biserial = (
                    (positive_rank_sum - negative_rank_sum) / rank_total
                    if rank_total else 0.0
                )
            elif differences:
                p_value = 1.0
                rank_biserial = 0.0
            else:
                p_value = None
                rank_biserial = None
            confidence_low = None
            confidence_high = None
            confidence_method = "N/A; fewer than 3 paired seed observations"
            if len(differences) >= 3:
                seed_material = "{}:{}".format(baseline, metric).encode("utf-8")
                random_seed = int(
                    hashlib.sha256(seed_material).hexdigest()[:8],
                    16,
                )
                rng = random.Random(random_seed)
                bootstrap_means = []
                for _ in range(10000):
                    sample = [
                        rng.choice(differences)
                        for _ in range(len(differences))
                    ]
                    bootstrap_means.append(mean_or_none(sample))
                confidence_low = percentile(bootstrap_means, 0.025)
                confidence_high = percentile(bootstrap_means, 0.975)
                confidence_method = (
                    "95% percentile bootstrap of paired-seed mean differences; "
                    "exploratory with at most 5 seeds"
                )
            rows.append({
                "metric": metric,
                "proposed_vs_baseline": baseline,
                "paired_seed_count": len(pairs),
                "paired_seeds": ";".join(str(seed) for seed, _ in pairs),
                "paired_seed_differences": ";".join(
                    "{}={:.12g}".format(seed, difference)
                    for seed, difference in pairs
                ),
                "mean_paired_difference_proposed_minus_baseline": (
                    mean_or_none(differences)
                ),
                "paired_median_difference": median_or_none(differences),
                "exact_wilcoxon_p_value": p_value,
                "holm_adjusted_p_value": None,
                "paired_rank_biserial_effect": rank_biserial,
                "confidence_interval_95_lower": confidence_low,
                "confidence_interval_95_upper": confidence_high,
                "confidence_interval_method": confidence_method,
                "status": (
                    "NOT_ESTIMABLE" if not pairs
                    else "INCOMPLETE_PAIRED_SEED_COVERAGE"
                    if len(pairs) < len(SEEDS)
                    else "EXPLORATORY_LOW_POWER_FIVE_SEEDS"
                ),
                "interpretation": (
                    "Five seeds provide low power. Treat the paired test, "
                    "effect size, and bootstrap interval as exploratory; do "
                    "not claim superiority from these estimates alone."
                ),
            })
    for _, metric in metric_sources:
        family = [
            row for row in rows
            if row["metric"] == metric
            and row["exact_wilcoxon_p_value"] is not None
        ]
        ordered = sorted(
            family,
            key=lambda row: row["exact_wilcoxon_p_value"],
        )
        running_max = 0.0
        family_size = len(ordered)
        for index, row in enumerate(ordered):
            adjusted = min(
                1.0,
                (family_size - index) * row["exact_wilcoxon_p_value"],
            )
            running_max = max(running_max, adjusted)
            row["holm_adjusted_p_value"] = running_max
    return rows


def percentile(values, proportion):
    if not values:
        return None
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    position = (len(ordered) - 1) * proportion
    low = int(math.floor(position))
    high = int(math.ceil(position))
    fraction = position - low
    return ordered[low] * (1.0 - fraction) + ordered[high] * fraction


def seed_descriptive_rows(safety, reliability, diversity):
    metric_sources = (
        (safety, "collision_count"),
        (safety, "collision_rate_pct"),
        (safety, "critical_discovery_count"),
        (safety, "critical_discovery_rate_pct"),
        (safety, "finite_min_ttc_count"),
        (safety, "minimum_ttc_s"),
        (safety, "feasibility_violation_rate_pct"),
        (safety, "mean_finite_min_ttc_s"),
        (safety, "median_finite_min_ttc_s"),
        (safety, "ttc_below_1_count"),
        (safety, "ttc_below_1_rate_pct_of_finite_ttc"),
        (safety, "ttc_below_2_count"),
        (safety, "ttc_below_2_rate_pct_of_finite_ttc"),
        (safety, "minimum_center_distance_m"),
        (safety, "center_distance_violation_rate_pct"),
        (safety, "mean_minimum_center_distance_m"),
        (safety, "median_minimum_center_distance_m"),
        (safety, "center_distance_below_8_count"),
        (safety, "finite_cut_in_ttc_count"),
        (safety, "minimum_cut_in_ttc_s"),
        (safety, "incomplete_maneuver_count"),
        (safety, "mean_max_closing_speed_mps"),
        (safety, "mean_derived_reaction_distance_m"),
        (safety, "minimum_bounding_box_projection_gap_m"),
        (safety, "mean_bounding_box_projection_gap_m"),
        (safety, "safety_violation_count"),
        (safety, "safety_violation_rate_pct"),
        (safety, "derived_safety_pass_count"),
        (reliability, "started_attempts"),
        (reliability, "target_progress_rate_pct"),
        (reliability, "valid_completion_yield_pct"),
        (reliability, "generation_failure_count"),
        (reliability, "generation_failure_rate_pct"),
        (reliability, "schema_rejection_count"),
        (reliability, "feasibility_rejection_count"),
        (reliability, "rejected_model_response_count"),
        (reliability, "retry_request_count"),
        (reliability, "llm_request_count"),
        (reliability, "llm_response_count"),
        (reliability, "llm_request_failure_count"),
        (reliability, "simulator_failure_records"),
        (reliability, "unresolved_or_interrupted_attempt_count"),
        (reliability, "mean_generation_time_s"),
        (reliability, "mean_simulation_execution_time_s"),
        (reliability, "scenario_validity_rate_pct"),
        (diversity, "unique_scenario_count"),
        (diversity, "duplicate_count"),
        (diversity, "pairwise_comparison_count"),
        (diversity, "mean_pairwise_normalized_l1_parameter_distance"),
        (diversity, "mean_marginal_parameter_range_coverage_pct"),
        (diversity, "redundancy_rate_pct"),
    )
    for parameter, _, _ in PARAMETERS:
        metric_sources += (
            (diversity, parameter + "_min"),
            (diversity, parameter + "_max"),
            (diversity, parameter + "_mean"),
        )
    rows = []
    for method in METHODS:
        for source_rows, metric in metric_sources:
            values = [
                number(row.get(metric))
                for row in source_rows
                if row["method"] == method
                and number(row.get(metric)) is not None
            ]
            confidence_low = None
            confidence_high = None
            confidence_method = "N/A; fewer than 3 observed seed values"
            if len(values) >= 3:
                seed_material = "{}:{}".format(method, metric).encode("utf-8")
                random_seed = int(
                    hashlib.sha256(seed_material).hexdigest()[:8],
                    16,
                )
                rng = random.Random(random_seed)
                bootstrap_means = []
                for _ in range(10000):
                    sample = [rng.choice(values) for _ in range(len(values))]
                    bootstrap_means.append(mean_or_none(sample))
                confidence_low = percentile(bootstrap_means, 0.025)
                confidence_high = percentile(bootstrap_means, 0.975)
                confidence_method = (
                    "95% percentile bootstrap of equal-weight seed means; "
                    "exploratory with at most 5 seeds"
                )
            rows.append({
                "method": method,
                "metric": metric,
                "observed_seed_count": len(values),
                "mean_equal_weight_seed_value": mean_or_none(values),
                "sample_standard_deviation": (
                    statistics.stdev(values) if len(values) > 1 else None
                ),
                "median": median_or_none(values),
                "interquartile_range_q1": percentile(values, 0.25),
                "interquartile_range_q3": percentile(values, 0.75),
                "confidence_interval_95_lower": confidence_low,
                "confidence_interval_95_upper": confidence_high,
                "confidence_interval_method": confidence_method,
            })
    return rows


def comprehensive_metric_rows(runs, attempts, generation_events, safety, reliability, diversity):
    rows = []

    def add(method, metric, value, unit, numerator, denominator, policy, better):
        rows.append({
            "method": method,
            "metric": metric,
            "value": value,
            "unit": unit,
            "numerator": numerator,
            "denominator": denominator,
            "missing_value_policy": policy,
            "aggregation": "pooled_observed_runs_unless_metric_says_equal_weight_seed",
            "direction": better,
            "evidence_status": "FINAL_FIVE_SEED_EVALUATION",
        })

    for method in METHODS:
        complete = [
            row for seed in SEEDS for row in runs[(seed, method)]
            if row.get("_valid_completed")
        ]
        method_safety = [row for row in safety if row["method"] == method]
        method_reliability = [row for row in reliability if row["method"] == method]
        method_diversity = [row for row in diversity if row["method"] == method]
        valid_count = len(complete)
        planned = TARGET * len(SEEDS)
        collisions = sum(truth(row.get("collision")) for row in complete)
        critical = sum(
            truth(row.get("collision"))
            or (
                number(row.get("min_ttc_s")) is not None
                and number(row.get("min_ttc_s")) < 1.0
            )
            for row in complete
        )
        ttc = finite_values(complete, "min_ttc_s")
        distance = finite_values(complete, "min_distance_m")
        cutin_ttc = finite_values(complete, "min_cut_in_ttc_s")
        closing = finite_values(complete, "max_closing_speed_mps")
        reaction = finite_values(complete, "estimated_reaction_distance_m")
        projection = finite_values(complete, "min_bounding_box_clearance_m")
        ttc_below_1 = sum(value < 1.0 for value in ttc)
        ttc_below_2 = sum(value < 2.0 for value in ttc)
        distance_violations = sum(value < 8.0 for value in distance)
        safety_violations = sum(
            int(row["safety_violation_count"]) for row in method_safety
        )
        safety_evaluable = sum(
            int(row["safety_evaluable_count"]) for row in method_safety
        )
        feasibility_violations = sum(
            int(row["feasibility_violation_count"]) for row in method_safety
        )
        feasibility_evaluable = sum(
            int(row["feasibility_evaluable_count"]) for row in method_safety
        )
        infeasible = [
            int(row["feasibility_rejection_count"])
            for row in method_safety
            if row["feasibility_rejection_count"] is not None
        ]
        feasibility_denominator = sum(
            int(row["feasibility_rejection_denominator_responses"])
            for row in method_safety
            if row["feasibility_rejection_denominator_responses"] is not None
        )
        started = sum(len(attempts[(seed, method)]) for seed in SEEDS)
        generation_failures = sum(
            int(row["generation_failure_count"]) for row in method_reliability
        )
        interrupted = sum(
            int(row["unresolved_or_interrupted_attempt_count"])
            for row in method_reliability
        )
        request_counts = [
            int(row["llm_request_count"])
            for row in method_reliability
            if row["llm_request_count"] not in (None, "")
        ]
        rejection_counts = [
            int(row["rejected_model_response_count"])
            for row in method_reliability
            if row["rejected_model_response_count"] not in (None, "")
        ]
        retry_counts = [
            int(row["retry_request_count"])
            for row in method_reliability
            if row["retry_request_count"] not in (None, "")
        ]
        schema_rejections = [
            int(row["schema_rejection_count"])
            for row in method_reliability
            if row["schema_rejection_count"] not in (None, "")
        ]
        unique_count = sum(int(row["unique_scenario_count"]) for row in method_diversity)
        duplicates = sum(int(row["duplicate_count"]) for row in method_diversity)
        generation_times = []
        if method != "proposed_g2v_v4_1":
            for seed in SEEDS:
                for attempt in attempts[(seed, method)]:
                    value = number(attempt.get("generation_time_s"))
                    if value is not None:
                        generation_times.append(value)
        simulation_times = [
            number(
                row.get("_wall_clock_time_s")
                if method == "proposed_g2v_v4_1"
                else row.get("wall_clock_time_s")
            )
            for row in complete
        ]
        simulation_times = [value for value in simulation_times if value is not None]

        add(method, "valid_completed_count", valid_count, "runs", valid_count, planned,
            "Failed/rejected/interrupted runs excluded; count shown over planned target.", "higher")
        add(method, "target_completion_rate", rate(valid_count, planned), "%",
            valid_count, planned, "Observed completions / all five-seed planned completions.", "higher")
        add(method, "started_attempt_count", started, "attempts", started, "N/A",
            "All durable outer-attempt starts.", "lower for equal completion count")
        add(method, "valid_completion_yield", rate(valid_count, started), "%",
            valid_count, started, "Valid completions / started attempts.", "higher")
        add(method, "generation_failure_count", generation_failures, "attempts",
            generation_failures, started, "Only explicit outer generation_failed statuses.", "lower")
        add(method, "recorded_llm_request_count",
            sum(request_counts) if request_counts else None,
            "requests", sum(request_counts) if request_counts else None,
            "N/A" if not request_counts else len(request_counts),
            "N/A when method logs do not preserve per-request records.", "lower for equal outcomes")
        add(method, "rejected_model_response_count",
            sum(rejection_counts) if rejection_counts else None,
            "responses", sum(rejection_counts) if rejection_counts else None,
            "N/A" if not rejection_counts else sum(request_counts),
            "N/A when method logs do not preserve response-level rejection events.", "lower")
        add(method, "retry_request_count",
            sum(retry_counts) if retry_counts else None,
            "requests", sum(retry_counts) if retry_counts else None,
            "N/A" if not retry_counts else (
                sum(request_counts) if request_counts else started
            ),
            "Retries remain distinct from rejected responses.", "lower")
        add(method, "schema_rejection_count",
            sum(schema_rejections) if schema_rejections else None,
            "responses", sum(schema_rejections) if schema_rejections else None,
            "N/A" if not schema_rejections else sum(request_counts),
            "N/A when per-response validation categories are not logged.", "lower")
        add(method, "unresolved_or_interrupted_attempt_count", interrupted, "attempts",
            interrupted, started, "Started attempts without terminal attempt result.", "lower")
        simulator_failures = sum(
            int(row["simulator_failure_records"]) for row in method_reliability
        )
        add(method, "recorded_simulator_failure_count", simulator_failures, "attempts",
            simulator_failures, started,
            "Explicit simulator_failed records; unmatched interrupted execution is separate.", "lower")
        completed_sims = sum(
            truth(row.get("simulation_completed"))
            for seed in SEEDS for row in runs[(seed, method)]
        )
        add(method, "scenario_validity_rate", rate(valid_count, completed_sims), "%",
            valid_count, completed_sims,
            "Verifier-valid completed runs / completed-or-recorded-failed simulator attempts.", "higher")
        add(method, "collision_count", collisions, "runs", collisions, valid_count,
            "Valid completed runs only.", "lower for safety")
        add(method, "collision_rate", rate(collisions, valid_count), "%",
            collisions, valid_count, "Valid completed runs only; zero/100% retained.", "lower for safety")
        add(method, "critical_discovery_count", critical, "runs", critical, valid_count,
            "Collision or finite minimum TTC < 1.0 s.", "higher for discovery")
        add(method, "critical_discovery_rate", rate(critical, valid_count), "%",
            critical, valid_count, "Valid completed runs; TTC remains null when unavailable.", "higher for discovery")
        add(method, "finite_minimum_ttc_count", len(ttc), "observations", len(ttc), valid_count,
            "Only finite recorded per-run minimum TTC values.", "N/A")
        add(method, "minimum_finite_ttc", min(ttc) if ttc else None, "s", len(ttc), len(ttc),
            "Null/non-finite values excluded, not imputed.", "lower for discovery")
        add(method, "mean_finite_minimum_ttc", mean_or_none(ttc), "s", len(ttc), len(ttc),
            "Mean of finite per-run minima only.", "lower for discovery")
        add(method, "median_finite_minimum_ttc", median_or_none(ttc), "s", len(ttc), len(ttc),
            "Median of finite per-run minima only.", "lower for discovery")
        add(method, "ttc_below_1_count", ttc_below_1, "runs", ttc_below_1, len(ttc),
            "Finite TTC values only; strict < 1.0 s.", "higher for discovery")
        add(method, "ttc_below_1_rate", rate(ttc_below_1, len(ttc)), "%",
            ttc_below_1, len(ttc), "Finite TTC denominator.", "higher for discovery")
        add(method, "ttc_below_2_count", ttc_below_2, "runs", ttc_below_2, len(ttc),
            "Finite TTC values only; strict < 2.0 s.", "higher for discovery")
        add(method, "ttc_below_2_rate", rate(ttc_below_2, len(ttc)), "%",
            ttc_below_2, len(ttc), "Finite TTC denominator.", "higher for discovery")
        add(method, "minimum_center_distance", min(distance) if distance else None, "m",
            len(distance), len(distance), "Finite distances only.", "lower for discovery")
        add(method, "mean_per_run_minimum_center_distance", mean_or_none(distance), "m",
            len(distance), len(distance), "Mean of finite per-run minimum center distances.", "lower for discovery")
        add(method, "median_per_run_minimum_center_distance", median_or_none(distance), "m",
            len(distance), len(distance), "Median of finite per-run minimum center distances.", "lower for discovery")
        add(method, "center_distance_below_8_count", distance_violations, "runs",
            distance_violations, len(distance), "Finite distances only; strict < 8.0 m.", "higher for discovery")
        add(method, "center_distance_below_8_rate", rate(distance_violations, len(distance)), "%",
            distance_violations, len(distance), "Finite distance denominator.", "higher for discovery")
        add(method, "finite_cut_in_ttc_count", len(cutin_ttc), "observations",
            len(cutin_ttc), valid_count, "Finite values only; incomplete maneuvers identified separately.", "N/A")
        add(method, "minimum_finite_cut_in_ttc", min(cutin_ttc) if cutin_ttc else None, "s",
            len(cutin_ttc), len(cutin_ttc), "No imputation; finite values only.", "lower for discovery")
        add(method, "incomplete_maneuver_count",
            sum(int(row["incomplete_maneuver_count"]) for row in method_safety),
            "runs",
            sum(int(row["incomplete_maneuver_count"]) for row in method_safety),
            valid_count, "Simulator completion is separate from maneuver completion.", "lower")
        add(method, "mean_max_closing_speed", mean_or_none(closing), "m/s", len(closing), len(closing),
            "Finite per-run maximum closing-speed values only.", "context-dependent")
        add(method, "mean_derived_reaction_distance", mean_or_none(reaction), "m",
            len(reaction), len(reaction), "Derived as ego speed at minimum TTC / 3.6 * TTC.", "context-dependent")
        add(method, "minimum_bounding_box_projection_gap", min(projection) if projection else None, "m",
            len(projection), len(projection), "XY separating-axis projection gap; not Euclidean physical clearance.", "lower")
        add(method, "mean_bounding_box_projection_gap", mean_or_none(projection), "m",
            len(projection), len(projection), "Finite projection gaps only; not Euclidean physical clearance.", "lower")
        add(method, "combined_safety_violation_count", safety_violations, "runs",
            safety_violations, safety_evaluable, "Collision OR finite TTC < 1.0 s OR center distance < 8.0 m, among evaluable runs.", "lower")
        add(method, "combined_safety_violation_rate", rate(safety_violations, safety_evaluable), "%",
            safety_violations, safety_evaluable, "Only runs with adequate collision/TTC-status/distance evidence.", "lower")
        add(method, "executed_scenario_feasibility_violation_count",
            feasibility_violations, "runs", feasibility_violations,
            feasibility_evaluable,
            "Recomputed from recorded scenario parameters using the frozen gap_at_cut_in > 2.0 m rule; missing parameters are unevaluable.",
            "lower")
        add(method, "executed_scenario_feasibility_violation_rate",
            rate(feasibility_violations, feasibility_evaluable), "%",
            feasibility_violations, feasibility_evaluable,
            "Recomputed from recorded scenario parameters using the frozen gap_at_cut_in > 2.0 m rule; missing parameters are unevaluable.",
            "lower")
        add(method, "feasibility_rejection_count",
            (
                sum(infeasible)
                if method == "proposed_g2v_v4_1" and infeasible
                else None
            ),
            "proposals",
            (
                sum(infeasible)
                if method == "proposed_g2v_v4_1" and infeasible
                else None
            ),
            feasibility_denominator if method == "proposed_g2v_v4_1" else None,
            "Candidate-level trace supports exact counts for G2V only; baseline N/A.", "lower")
        add(method, "feasibility_rejection_rate",
            (
                rate(sum(infeasible), feasibility_denominator)
                if method == "proposed_g2v_v4_1" and infeasible
                else None
            ),
            "%", sum(infeasible) if method == "proposed_g2v_v4_1" and infeasible else None,
            feasibility_denominator if method == "proposed_g2v_v4_1" else None,
            "Rejected infeasible candidate responses / G2V model responses; baseline N/A.", "lower")
        add(method, "mean_generation_time", mean_or_none(generation_times), "s/attempt",
            len(generation_times), len(generation_times),
            "G2V durations not persisted; N/A. Baselines use recorded attempt durations.", "lower")
        add(method, "mean_simulation_execution_time", mean_or_none(simulation_times), "s/run",
            len(simulation_times), len(simulation_times),
            "Only recorded CARLA-completed run durations.", "lower")
        add(method, "unique_scenario_count", unique_count, "scenarios", unique_count, valid_count,
            "Distinct scenario IDs among valid completed runs, summed within seed.", "higher")
        add(method, "duplicate_count", duplicates, "scenarios", duplicates, valid_count,
            "Duplicate IDs among valid completed runs.", "lower")
        add(method, "redundancy_rate", rate(duplicates, valid_count), "%",
            duplicates, valid_count, "Duplicate completed scenario IDs / valid completions.", "lower")
        diversity_values = [
            number(row.get("mean_pairwise_normalized_l1_parameter_distance"))
            for row in method_diversity
        ]
        diversity_values = [value for value in diversity_values if value is not None]
        coverage_values = [
            number(row.get("mean_marginal_parameter_range_coverage_pct"))
            for row in method_diversity
        ]
        coverage_values = [value for value in coverage_values if value is not None]
        add(method, "mean_pairwise_normalized_l1_parameter_diversity",
            mean_or_none(diversity_values), "normalized distance",
            len(diversity_values), len(diversity_values),
            "Equal-weight mean of observed seed/method values; four continuous parameters.", "higher")
        add(method, "mean_marginal_parameter_range_coverage",
            mean_or_none(coverage_values), "%", len(coverage_values), len(coverage_values),
            "Equal-weight mean of seed-level marginal spans over four frozen ranges.", "higher")
        add(method, "precision_recall_f1_accuracy", None, "N/A", 0, None,
            "No shared independent ground-truth classification task.", "N/A")
    return rows


def make_plots(safety, seed_results, diversity):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("matplotlib unavailable; publication figures not generated")
        return

    labels = {
        "random": "Random",
        "search_only": "Search-only",
        "llm_only": "Independent LLM",
        "scenic_dsl": "Scenic-inspired DSL",
        "chatscene": "ChatScene-inspired",
        "proposed_g2v_v4_1": "G2V-V4.1",
    }
    methods = list(METHODS)
    colors = {
        9501: "#4472C4",
        9502: "#70AD47",
        9503: "#ED7D31",
        9504: "#A5A5A5",
        9505: "#8064A2",
    }
    positions = list(range(len(methods)))
    width = 0.15

    fig, axis = plt.subplots(figsize=(13, 6))
    for seed_offset, seed in enumerate(SEEDS):
        values = []
        for method in methods:
            item = next(
                row for row in safety
                if row["seed"] == seed and row["method"] == method
            )
            value = item.get("collision_rate_pct")
            values.append(float("nan") if value is None else value)
        offset = (seed_offset - (len(SEEDS) - 1) / 2.0) * width
        x_values = [position + offset for position in positions]
        axis.bar(
            x_values,
            values,
            width=width,
            color=colors[seed],
            label="Seed %d" % seed,
        )
        for x_value, value in zip(x_values, values):
            if value == 0:
                axis.scatter(
                    [x_value],
                    [0],
                    marker="D",
                    s=20,
                    color=colors[seed],
                    zorder=4,
                )
                axis.annotate(
                    "0%",
                    (x_value, 0),
                    xytext=(0, 6 + seed_offset * 3),
                    textcoords="offset points",
                    ha="center",
                    fontsize=8,
                    color=colors[seed],
                )
    axis.set_xticks(positions)
    axis.set_xticklabels(
        [labels[method] for method in methods],
        rotation=18,
        ha="right",
    )
    axis.set_ylabel("Collision rate among valid completed simulations (%)")
    axis.set_ylim(0, 105)
    axis.set_title("Collision rate by method and pre-registered seed")
    axis.legend(title="Seed", ncol=5, loc="upper center")
    axis.grid(axis="y", alpha=0.25)
    fig.text(
        0.5,
        0.01,
        "Denominator: valid completed simulations per method/seed; "
        "0% values are marked at baseline; missing values are omitted.",
        ha="center",
        fontsize=9,
    )
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(
        EVIDENCE / "FINAL_COLLISION_RATES_BY_SEED.png",
        dpi=220,
        bbox_inches="tight",
    )
    plt.close(fig)

    fig, axis = plt.subplots(figsize=(13, 6))
    for seed_offset, seed in enumerate(SEEDS):
        values = []
        for method in methods:
            item = next(
                row for row in seed_results
                if row["seed"] == seed and row["method"] == method
            )
            values.append(item["valid_completed"])
        offset = (seed_offset - (len(SEEDS) - 1) / 2.0) * width
        axis.bar(
            [position + offset for position in positions],
            values,
            width=width,
            color=colors[seed],
            label="Seed %d" % seed,
        )
    axis.axhline(3, color="#C00000", linestyle="--", label="Per-cell target: 3")
    axis.set_xticks(positions)
    axis.set_xticklabels(
        [labels[method] for method in methods],
        rotation=18,
        ha="right",
    )
    axis.set_ylabel("Valid completed simulations (count)")
    axis.set_ylim(0, 3.6)
    axis.set_title("Valid completions by method and pre-registered seed")
    axis.legend(title="Seed / target", ncol=3, loc="upper center")
    axis.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    fig.savefig(
        EVIDENCE / "FINAL_COMPLETION_COUNTS_BY_SEED.png",
        dpi=220,
        bbox_inches="tight",
    )
    plt.close(fig)

    fig, axes = plt.subplots(2, 1, figsize=(13, 10), sharex=True)
    diversity_metrics = (
        ("mean_pairwise_normalized_l1_parameter_distance",
         "Mean pairwise normalized L1 distance (0-1)", 1.0),
        ("mean_marginal_parameter_range_coverage_pct",
         "Mean marginal parameter-range coverage (%)", 100.0),
    )
    for axis, (metric, ylabel, maximum) in zip(axes, diversity_metrics):
        for seed_offset, seed in enumerate(SEEDS):
            values = []
            for method in methods:
                item = next(
                    row for row in diversity
                    if row["seed"] == seed and row["method"] == method
                )
                value = item.get(metric)
                values.append(float("nan") if value is None else value)
            offset = (seed_offset - (len(SEEDS) - 1) / 2.0) * width
            axis.bar(
                [position + offset for position in positions],
                values,
                width=width,
                color=colors[seed],
                label="Seed %d" % seed,
            )
        axis.set_ylabel(ylabel)
        axis.set_ylim(0, maximum * 1.05)
        axis.grid(axis="y", alpha=0.25)
    axes[0].set_title("Parameter-space diversity and coverage by seed")
    axes[1].set_xticks(positions)
    axes[1].set_xticklabels(
        [labels[method] for method in methods],
        rotation=18,
        ha="right",
    )
    axes[0].legend(title="Seed", ncol=5, loc="upper center")
    fig.text(
        0.5,
        0.01,
        "Diversity is mean pairwise normalized L1 distance over four "
        "continuous parameters; coverage is mean marginal range span.",
        ha="center",
        fontsize=9,
    )
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(
        EVIDENCE / "FINAL_PARAMETER_DIVERSITY_AND_COVERAGE.png",
        dpi=220,
        bbox_inches="tight",
    )
    plt.close(fig)


def tree_hashes(path):
    return {
        str(file.relative_to(path)): hashlib.sha256(file.read_bytes()).hexdigest()
        for file in sorted(path.rglob("*"))
        if file.is_file()
    }


def integrity_checks(runs, attempts):
    actual_cells = {}
    run_ids = []
    scenario_ids = []
    for (seed, method), records in runs.items():
        actual_cells[(seed, method)] = sum(
            bool(row.get("_valid_completed")) for row in records
        )
        for row in records:
            if not row.get("_valid_completed"):
                continue
            if method == "proposed_g2v_v4_1":
                scenario_id = row.get("_scenario_id")
                if scenario_id:
                    run_ids.append("%s:%s" % (method, scenario_id))
                    scenario_ids.append(scenario_id)
            else:
                run_id = row.get("run_id")
                if run_id:
                    run_ids.append(run_id)
                scenario_id = row.get("scenario_id")
                if scenario_id:
                    scenario_ids.append(scenario_id)

    comparisons = {}
    for seed in SEEDS:
        source_baseline = ROOT / "results" / "raw" / (
            "final_v41_repair_seed_%d" % seed
        )
        copy_baseline = EVIDENCE / "raw_final_baselines" / (
            "final_v41_repair_seed_%d" % seed
        )
        source_g2v = ROOT / "results" / "g2v_v4_1" / (
            "g2v_v4_1_repair_seed_%d" % seed
        )
        copy_g2v = EVIDENCE / "raw_final_g2v_v4_1" / (
            "g2v_v4_1_repair_seed_%d" % seed
        )
        comparisons["baseline_%d" % seed] = (
            tree_hashes(source_baseline) == tree_hashes(copy_baseline)
        )
        comparisons["g2v_%d" % seed] = (
            tree_hashes(source_g2v) == tree_hashes(copy_g2v)
        )

    valid_total = sum(actual_cells.values())
    feasibility_results = [
        evaluate_cut_in_feasibility(row)
        for (seed, method), records in runs.items()
        for row in records if row.get("_valid_completed")
    ]
    feasibility_assessed = [
        result for result in feasibility_results
        if number(result.get("predicted_gap_at_cut_in_m")) is not None
    ]
    feasibility_violation_count = sum(
        not result["feasible"] for result in feasibility_assessed
    )
    starts = sum(
        len(attempts[(seed, method)])
        for seed in SEEDS for method in METHODS
    )
    expected_cells = len(SEEDS) * len(METHODS)
    checks = {
        "status": "INCOMPLETE_OR_INTEGRITY_FAILURE",
        "expected_method_seed_cells": expected_cells,
        "reported_method_seed_cells": expected_cells,
        "methods_exactly_six": sorted(METHODS) == sorted(
            ("random", "search_only", "llm_only", "scenic_dsl", "chatscene", "proposed_g2v_v4_1")
        ),
        "seed_grid_exactly_9501_to_9505": list(SEEDS) == [9501, 9502, 9503, 9504, 9505],
        "valid_completed_count": valid_total,
        "planned_valid_completed_count": 90,
        "shortfall": 90 - valid_total,
        "valid_completed_feasibility_evaluable_count": len(feasibility_assessed),
        "valid_completed_feasibility_unevaluable_count": (
            valid_total - len(feasibility_assessed)
        ),
        "valid_completed_feasibility_violation_count": feasibility_violation_count,
        "frozen_feasibility_rule": "predicted_gap_at_cut_in_m > 2.0",
        "all_30_method_seed_cells_have_three_valid_completions": all(
            actual_cells[(seed, method)] == TARGET
            for seed in SEEDS for method in METHODS
        ),
        "started_outer_attempt_count": starts,
        "unique_result_ids": len(run_ids) == len(set(run_ids)),
        "unique_scenario_ids": len(scenario_ids) == len(set(scenario_ids)),
        "final_raw_copy_hashes_match_sources": comparisons,
        "all_final_raw_copy_hashes_match_sources": all(comparisons.values()),
        "seed_method_valid_completion_counts": {
            "%d:%s" % (seed, method): actual_cells[(seed, method)]
            for seed in SEEDS for method in METHODS
        },
        "statistical_paired_seed_pool_size": len(SEEDS),
        "final_six_method_five_seed_claim_supported": (
            valid_total == 90
            and all(
                actual_cells[(seed, method)] == TARGET
                for seed in SEEDS for method in METHODS
            )
            and len(run_ids) == len(set(run_ids))
            and len(scenario_ids) == len(set(scenario_ids))
            and all(comparisons.values())
        ),
    }
    checks["status"] = (
        "COMPLETE_INTEGRITY_CHECKS_PASS"
        if checks["final_six_method_five_seed_claim_supported"]
        else "INCOMPLETE_OR_INTEGRITY_FAILURE"
    )
    return checks


def main():
    runs, attempts, generation_events = load_runs_and_attempts()
    reliability, failure_rows = reliability_rows(runs, attempts, generation_events)
    safety = safety_rows(runs, attempts, generation_events)
    diversity = diversity_rows(runs)

    seed_results = []
    for seed in SEEDS:
        for method in METHODS:
            rel = next(
                row for row in reliability
                if row["seed"] == seed and row["method"] == method
            )
            seed_results.append({
                "seed": seed,
                "method": method,
                "started_attempts": rel["started_attempts"],
                "valid_completed": rel["valid_completed"],
                "target_valid_completed": TARGET,
                "target_progress_rate_pct": rel["target_progress_rate_pct"],
                "target_reached": rel["target_reached"],
                "generation_failure_count": rel["generation_failure_count"],
                "simulator_failure_records": rel["simulator_failure_records"],
                "unresolved_or_interrupted_attempt_count": (
                    rel["unresolved_or_interrupted_attempt_count"]
                ),
            })

    method_summary = method_rows(seed_results, safety, reliability)
    statistical = statistical_rows(safety, reliability, diversity)
    descriptive = seed_descriptive_rows(safety, reliability, diversity)
    all_metrics = comprehensive_metric_rows(
        runs, attempts, generation_events, safety, reliability, diversity
    )
    write_csv(
        "SEED_LEVEL_RESULTS.csv",
        seed_results,
        list(seed_results[0].keys()),
    )
    write_csv(
        "FINAL_PER_SEED_RESULTS.csv",
        seed_results,
        list(seed_results[0].keys()),
    )
    write_csv("SAFETY_METRICS.csv", safety, list(safety[0].keys()))
    write_csv("FINAL_SAFETY_METRICS.csv", safety, list(safety[0].keys()))
    write_csv(
        "GENERATION_RELIABILITY.csv",
        reliability,
        list(reliability[0].keys()),
    )
    write_csv(
        "FINAL_GENERATION_RELIABILITY.csv",
        reliability,
        list(reliability[0].keys()),
    )
    write_csv("DIVERSITY_METRICS.csv", diversity, list(diversity[0].keys()))
    write_csv("FINAL_DIVERSITY_METRICS.csv", diversity, list(diversity[0].keys()))
    write_csv(
        "METHOD_COMPARISON.csv",
        method_summary,
        list(method_summary[0].keys()),
    )
    write_csv(
        "STATISTICAL_COMPARISON.csv",
        statistical,
        list(statistical[0].keys()),
    )
    write_csv(
        "FINAL_STATISTICAL_ANALYSIS.csv",
        statistical,
        list(statistical[0].keys()),
    )
    write_csv(
        "SEED_DESCRIPTIVE_SUMMARY.csv",
        descriptive,
        list(descriptive[0].keys()),
    )
    write_csv(
        "FINAL_ALL_METRICS_COMPARISON.csv",
        all_metrics,
        list(all_metrics[0].keys()),
    )
    failure_columns = (
        "seed", "method", "attempt_index", "event_type", "category",
        "reason", "retry_index",
    )
    write_csv("FAILURE_AND_RETRY_LOG.csv", failure_rows, failure_columns)
    make_plots(safety, seed_results, diversity)
    checks = integrity_checks(runs, attempts)
    (EVIDENCE / "INTEGRITY_CHECKS.json").write_text(
        json.dumps(checks, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    baseline_target = sum(
        int(row["valid_completed_count"]) for row in method_summary
        if row["method"] in BASELINES
    )
    total_valid = sum(int(row["valid_completed_count"]) for row in method_summary)
    print(json.dumps({
        "valid_completed_total": total_valid,
        "planned_total": 90,
        "baseline_valid_completed": baseline_target,
        "integrity_checks_passed": (
            checks["methods_exactly_six"]
            and checks["seed_grid_exactly_9501_to_9505"]
            and checks["unique_result_ids"]
            and checks["unique_scenario_ids"]
            and checks["all_final_raw_copy_hashes_match_sources"]
            and checks[
                "all_30_method_seed_cells_have_three_valid_completions"
            ]
            and checks["valid_completed_count"] == 90
        ),
        "methods": method_summary,
    }, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
