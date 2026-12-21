"""Run the bounded, actual CARLA/Ollama G2V-V4 pilot."""
from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import math
import platform
import shutil
import socket
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.carla_sim.simulator import CarlaSimulator
from src.g2v_v4.adaptation import bounded_adaptations
from src.g2v_v4.diversity import (
    is_near_duplicate,
    normalized_l1,
)
from src.g2v_v4.feedback import build_feedback
from src.g2v_v4.generation import G2Vv4GenerationError, G2Vv4Generator
from src.g2v_v4.selection import select_candidate
from src.llm.client import OllamaClient
from src.scenario.schema import CutInScenario
from src.g2v_v4.validation import validate_candidate
from src.verification.safety_verifier import verify_samples


WORKSPACE = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG = WORKSPACE / "config" / "g2v_v4_pilot.yaml"


def _json_safe(value: Any) -> Any:
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, dict):
        return {key: _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    if hasattr(value, "as_dict"):
        return _json_safe(value.as_dict())
    return value


def _append_event(path: Path, event: Dict[str, Any]) -> None:
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(_json_safe(event), sort_keys=True, allow_nan=False))
        handle.write("\n")
        handle.flush()


def _load_config(path: Path) -> Dict[str, Any]:
    with path.open(encoding="utf-8") as handle:
        config = yaml.safe_load(handle)
    if not isinstance(config, dict):
        raise ValueError("V4 pilot config must be a mapping")
    settings = config["g2v_v4"]
    weights = settings["selection_weights"]
    expected_weights = {
        "critical_scenario_potential",
        "batch_diversity",
        "region_coverage",
        "novelty",
        "feedback_alignment",
        "generation_reliability",
    }
    if set(weights) != expected_weights:
        raise ValueError("V4 candidate-selection weights do not match the documented objectives")
    if any(float(value) < 0.0 for value in weights.values()) or not math.isclose(
        sum(float(value) for value in weights.values()),
        1.0,
        rel_tol=0.0,
        abs_tol=1e-9,
    ):
        raise ValueError("V4 candidate-selection weights must sum to 1.0")
    pilot = settings["pilot"]
    seeds = [int(value) for value in pilot["seeds"]]
    if len(set(seeds)) != len(seeds):
        raise ValueError("V4 pilot seeds must be unique")
    if not 1 <= len(seeds) <= 3 or not 1 <= int(pilot["attempts_per_seed"]) <= 3:
        raise ValueError("The controlled pilot is capped at three seeds and three attempts per seed")
    for lower, upper in settings["seed_protection"]["forbidden_ranges"]:
        overlap = [seed for seed in seeds if int(lower) <= seed <= int(upper)]
        if overlap:
            raise ValueError(
                "V4 pilot seeds overlap protected range {}-{}: {}".format(
                    lower, upper, overlap
                )
            )
    return config


def _preflight(config: Dict[str, Any]) -> Dict[str, Any]:
    carla = config["carla"]
    try:
        with socket.create_connection(
            (carla["host"], int(carla["port"])),
            timeout=3.0,
        ):
            pass
    except OSError as error:
        raise RuntimeError(
            "CARLA RPC endpoint {}:{} is unavailable: {}".format(
                carla["host"], carla["port"], error
            )
        )

    tags_url = config["ollama"]["host"].rstrip("/") + "/api/tags"
    try:
        with urllib.request.urlopen(tags_url, timeout=5.0) as response:
            tags = json.loads(response.read().decode("utf-8"))
    except (OSError, ValueError, urllib.error.URLError) as error:
        raise RuntimeError("Ollama tags endpoint is unavailable: {}".format(error))
    model_names = [
        item.get("name")
        for item in tags.get("models", [])
        if isinstance(item, dict)
    ]
    if config["ollama"]["model"] not in model_names:
        raise RuntimeError(
            "Required Ollama model {!r} is not installed; available models: {}".format(
                config["ollama"]["model"], model_names
            )
        )
    return {
        "carla_rpc_reachable": True,
        "carla_town_requested": carla["town"],
        "ollama_reachable": True,
        "ollama_models": model_names,
        "required_ollama_model": config["ollama"]["model"],
    }


def _attempt_seed(master_seed: int, attempt_index: int) -> int:
    return int(master_seed) * 100 + int(attempt_index)


def _history_record(
    scenario: CutInScenario,
    verification: Optional[Dict[str, Any]],
) -> Dict[str, Any]:
    return {
        "parameters": scenario.model_dump(),
        "verification": verification,
    }


def _select(
    candidates: Sequence[CutInScenario],
    trace: Sequence[Dict[str, Any]],
    config: Dict[str, Any],
    history: Sequence[Dict[str, Any]],
    previous: Optional[CutInScenario],
    feedback: Optional[Dict[str, Any]],
    seed: int,
    event_path: Path,
    attempt_index: int,
):
    previous_data = previous.model_dump() if previous is not None else None
    try:
        selection = select_candidate(
            candidates,
            trace,
            config,
            history,
            previous_data,
            feedback,
        )
        return selection, trace
    except ValueError as error:
        if (
            "No novel feasible candidate is available" not in str(error)
            or previous is None
            or feedback is None
        ):
            raise
        _append_event(event_path, {
            "event": "llm_candidate_batch_unselectable",
            "attempt_index": attempt_index,
            "reason": str(error),
        })

    adaptations = bounded_adaptations(
        previous,
        feedback,
        config,
        int(config["g2v_v4"]["fallback_adaptation_limit"]),
        seed,
    )
    fallback_candidates = []
    fallback_trace = []
    for candidate_index, record in enumerate(adaptations):
        candidate = record.get("candidate")
        row = dict(record)
        row.pop("candidate", None)
        row.update({
            "event": "fallback_mutation",
            "attempt_index": attempt_index,
            "candidate_index": candidate_index,
        })
        if record["status"] == "accepted_feasible" and candidate is not None:
            decision = validate_candidate(candidate, config)
            row["pre_carla_feasibility"] = decision
            if not decision["feasible"]:
                row["status"] = "rejected_infeasible_at_fallback_gate"
                row["reason"] = decision["rejection_reason"]
            else:
                fallback_candidates.append(candidate)
                fallback_trace.append({
                    "candidate_index": candidate_index,
                    "status": "accepted_feasible",
                    "scenario": candidate.model_dump(),
                    "generation_reliability": 1.0,
                })
        _append_event(event_path, row)
    if not fallback_candidates:
        raise ValueError("No feasible non-duplicate bounded fallback candidate")
    selection = select_candidate(
        fallback_candidates,
        fallback_trace,
        config,
        history,
        previous_data,
        feedback,
        source="fallback_mutation",
    )
    return selection, list(trace) + fallback_trace


def _summarize(
    records: Sequence[Dict[str, Any]],
    config: Dict[str, Any],
    seeds: Sequence[int],
) -> Dict[str, Any]:
    completed = [
        row for row in records
        if isinstance(row.get("verification"), dict)
        and row["verification"].get("simulation_completed") is True
    ]
    valid = [
        row for row in completed
        if row["verification"].get("valid") is True
    ]
    critical = [
        row for row in valid
        if row["verification"].get("collision") is True
        or (
            row["verification"].get("min_ttc_s") is not None
            and float(row["verification"]["min_ttc_s"])
            < float(config["safety"]["critical_ttc_threshold_s"])
        )
    ]
    pairwise = [
        normalized_l1(first["scenario"], second["scenario"], config)
        for first, second in itertools.combinations(valid, 2)
    ]
    finite_ttc = [
        float(row["verification"]["min_ttc_s"])
        for row in valid
        if row["verification"].get("min_ttc_s") is not None
        and math.isfinite(float(row["verification"]["min_ttc_s"]))
    ]
    finite_cut_in_ttc = [
        float(row["verification"]["min_cut_in_ttc_s"])
        for row in valid
        if row["verification"].get("min_cut_in_ttc_s") is not None
        and math.isfinite(float(row["verification"]["min_cut_in_ttc_s"]))
    ]
    finite_distance = [
        float(row["verification"]["min_distance_m"])
        for row in valid
        if row["verification"].get("min_distance_m") is not None
        and math.isfinite(float(row["verification"]["min_distance_m"]))
    ]
    finite_clearance = [
        float(row["verification"]["min_bounding_box_clearance_m"])
        for row in valid
        if row["verification"].get("min_bounding_box_clearance_m") is not None
        and math.isfinite(float(row["verification"]["min_bounding_box_clearance_m"]))
    ]
    critical_ttc = [
        row for row in valid
        if row["verification"].get("min_ttc_s") is not None
        and float(row["verification"]["min_ttc_s"])
        < float(config["safety"]["critical_ttc_threshold_s"])
    ]
    distance_violations = [
        row for row in valid
        if row["verification"].get("min_distance_m") is not None
        and float(row["verification"]["min_distance_m"])
        < float(config["safety"]["small_distance_threshold_m"])
    ]
    safety_violations = [
        row for row in valid
        if row["verification"].get("collision") is True
        or row in critical_ttc
        or row in distance_violations
    ]
    near_critical = [
        row for row in valid
        if row["verification"].get("risk_level") == "NEAR_CRITICAL"
    ]
    completed_scenarios = [
        row for row in completed if isinstance(row.get("scenario"), dict)
    ]
    unique_parameters = {
        tuple(
            row["scenario"].get(field)
            for field in (
                "ego_speed_kmh",
                "npc_speed_kmh",
                "initial_distance_m",
                "cut_in_time_s",
                "simulation_duration_s",
            )
        )
        for row in completed_scenarios
    }
    coverage = {}
    for field in (
        "ego_speed_kmh",
        "npc_speed_kmh",
        "initial_distance_m",
        "cut_in_time_s",
    ):
        low, high = (float(value) for value in config["scenario"]["bounds"][field])
        values = [
            float(row["scenario"][field])
            for row in valid
            if row.get("scenario", {}).get(field) is not None
        ]
        coverage[field + "_range_coverage_pct"] = (
            100.0 * (max(values) - min(values)) / (high - low)
            if values and high > low else None
        )
    available_coverage = [
        value for value in coverage.values() if value is not None
    ]
    coverage["parameter_space_coverage_pct"] = (
        sum(available_coverage) / len(available_coverage)
        if available_coverage else None
    )
    retry_counts = [
        sum(row.get("status") == "rejected" for row in record.get("generation_trace", []))
        for record in records
    ]
    cut_in_completed = sum(
        row["verification"].get("cut_in_completed") is True
        for row in valid
    )
    unknown_risk = sum(
        row["verification"].get("risk_level") == "UNKNOWN"
        for row in valid
    )
    generation_times = [
        float(row["generation_time_s"])
        for row in records
        if row.get("generation_time_s") is not None
        and math.isfinite(float(row["generation_time_s"]))
    ]
    duplicate_count = sum(bool(row.get("duplicate_flag")) for row in records)
    simulated = [
        row for row in records
        if row.get("verification") is not None
    ]
    return {
        "status": "real_carla_ollama_pilot",
        "seeds": list(seeds),
        "planned_attempts": len(seeds) * int(config["g2v_v4"]["pilot"]["attempts_per_seed"]),
        "attempts_recorded": len(records),
        "valid_completed_simulations": len(valid),
        "carla_completed_simulations": len(completed),
        "generation_failures": sum(row["status"] == "generation_failed" for row in records),
        "simulation_failures": sum(row["status"] == "simulation_failed" for row in records),
        "invalid_completed_simulations": len(completed) - len(valid),
        "completion_rate_pct": 100.0 * len(valid) / len(records) if records else None,
        "carla_completion_rate_pct": 100.0 * len(completed) / len(records) if records else None,
        "critical_scenario_rate_pct": 100.0 * len(critical) / len(valid) if valid else None,
        "critical_scenario_count": len(critical),
        "collision_count_valid_runs": sum(row["verification"].get("collision") is True for row in valid),
        "collision_rate_pct": 100.0 * sum(
            row["verification"].get("collision") is True for row in valid
        ) / len(valid) if valid else None,
        "ttc_critical_event_count": len(critical_ttc),
        "ttc_critical_event_rate_pct": 100.0 * len(critical_ttc) / len(valid) if valid else None,
        "minimum_distance_violation_count": len(distance_violations),
        "minimum_distance_violation_rate_pct": 100.0 * len(distance_violations) / len(valid) if valid else None,
        "safety_violation_count": len(safety_violations),
        "safety_violation_rate_pct": 100.0 * len(safety_violations) / len(valid) if valid else None,
        "near_critical_rate_pct": 100.0 * len(near_critical) / len(valid) if valid else None,
        "finite_min_ttc_count": len(finite_ttc),
        "mean_min_ttc_s": sum(finite_ttc) / len(finite_ttc) if finite_ttc else None,
        "finite_min_cut_in_ttc_count": len(finite_cut_in_ttc),
        "mean_min_cut_in_ttc_s": (
            sum(finite_cut_in_ttc) / len(finite_cut_in_ttc)
            if finite_cut_in_ttc else None
        ),
        "mean_min_distance_m": sum(finite_distance) / len(finite_distance) if finite_distance else None,
        "mean_min_bounding_box_clearance_m": (
            sum(finite_clearance) / len(finite_clearance)
            if finite_clearance else None
        ),
        "cut_in_completed_count": cut_in_completed,
        "cut_in_completed_rate_pct": (
            100.0 * cut_in_completed / len(valid) if valid else None
        ),
        "unknown_risk_count": unknown_risk,
        "redundancy_rate_pct": 100.0 * duplicate_count / len(simulated) if simulated else None,
        "unique_scenario_count": len(unique_parameters),
        "mean_pairwise_effective_parameter_distance": (
            sum(pairwise) / len(pairwise) if pairwise else 0.0
        ),
        "parameter_space_coverage": coverage,
        "llm_retry_count": sum(retry_counts),
        "llm_retry_rate_pct": (
            100.0 * sum(count > 0 for count in retry_counts) / len(records)
            if records else None
        ),
        "mean_generation_time_s": (
            sum(generation_times) / len(generation_times)
            if generation_times else None
        ),
        "fallback_use_rate_pct": (
            100.0 * sum(
                row.get("selection", {}).get("source") == "fallback_mutation"
                for row in records
            ) / len(records)
            if records else None
        ),
        "pilot_is_not_a_full_v3_comparison": True,
    }


def run_pilot(config_path: Path, config: Dict[str, Any], preflight: Dict[str, Any]) -> Path:
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    experiment_id = "g2v_v4_pilot_{}".format(timestamp)
    root = WORKSPACE / "results" / "g2v_v4_pilot" / experiment_id
    root.mkdir(parents=True, exist_ok=False)
    shutil.copy2(str(config_path), str(root / "config.yaml"))
    with (root / "metadata.json").open("x", encoding="utf-8") as handle:
        json.dump({
            "experiment_id": experiment_id,
            "created_at_utc": datetime.now(timezone.utc).isoformat(),
            "runtime": {
                "python_version": sys.version,
                "platform": platform.platform(),
            },
            "preflight": preflight,
            "seed_role": "g2v_v4_development_pilot",
            "configuration_sha256": hashlib.sha256(
                config_path.read_bytes()
            ).hexdigest(),
            "simulation_settings_reference": (
                "results/raw/g2v_joint_feas_final_v3_4301_v1/config.yaml"
            ),
            "raw_attempt_records": "attempts.jsonl",
        }, handle, indent=2, allow_nan=False)

    events_path = root / "attempts.jsonl"
    records: List[Dict[str, Any]] = []
    simulator = CarlaSimulator(config)
    client = OllamaClient(
        config["ollama"]["host"],
        config["ollama"]["model"],
        config["ollama"]["timeout_seconds"],
    )
    generator = G2Vv4Generator(client, config)
    attempts_per_seed = int(config["g2v_v4"]["pilot"]["attempts_per_seed"])
    seeds = [int(value) for value in config["g2v_v4"]["pilot"]["seeds"]]

    for master_seed in seeds:
        history: List[Dict[str, Any]] = []
        previous: Optional[CutInScenario] = None
        feedback: Optional[Dict[str, Any]] = None
        for attempt_index in range(attempts_per_seed):
            run_seed = _attempt_seed(master_seed, attempt_index)
            base = {
                "event": "attempt",
                "master_seed": master_seed,
                "run_seed": run_seed,
                "attempt_index": attempt_index,
                "scenario": None,
                "verification": None,
                "generation_trace": [],
                "selection": None,
                "duplicate_flag": False,
            }
            _append_event(events_path, dict(base, status="started"))
            generation_start = time.perf_counter()
            try:
                candidates, trace = generator.generate_candidates(
                    run_seed,
                    int(config["g2v_v4"]["candidate_limit"]),
                    feedback=feedback,
                    previous=previous.model_dump() if previous is not None else None,
                    history=history,
                    on_trace_update=lambda row: _append_event(events_path, {
                        "event": "generation_trace",
                        "master_seed": master_seed,
                        "run_seed": run_seed,
                        "attempt_index": attempt_index,
                        "trace": row,
                    }),
                )
                selection, selected_trace = _select(
                    candidates,
                    trace,
                    config,
                    history,
                    previous,
                    feedback,
                    run_seed,
                    events_path,
                    attempt_index,
                )
                scenario = selection.selected
                feasibility = validate_candidate(scenario, config)
                if not feasibility["feasible"]:
                    raise ValueError(
                        "Candidate failed the immediate pre-CARLA feasibility gate: {}".format(
                            feasibility["rejection_reason"]
                        )
                    )
                duplicate = is_near_duplicate(
                    scenario,
                    history,
                    config,
                    float(config["g2v_v4"]["near_duplicate_distance"]),
                )
                _append_event(events_path, {
                    "event": "candidate_selected",
                    "master_seed": master_seed,
                    "run_seed": run_seed,
                    "attempt_index": attempt_index,
                    "scenario": scenario.model_dump(),
                    "selection": selection.as_dict(),
                    "generation_trace": list(selected_trace),
                    "feasibility": feasibility,
                    "duplicate_flag": duplicate,
                    "generation_time_s": time.perf_counter() - generation_start,
                })
            except G2Vv4GenerationError as error:
                record = dict(base)
                record.update({
                    "status": "generation_failed",
                    "failure_category": error.category,
                    "failure_reason": str(error),
                    "generation_trace": error.trace,
                    "generation_time_s": time.perf_counter() - generation_start,
                })
                records.append(record)
                _append_event(events_path, record)
                continue
            except (TypeError, ValueError, RuntimeError) as error:
                record = dict(base)
                record.update({
                    "status": "generation_failed",
                    "failure_category": "candidate_selection_or_validation_failure",
                    "failure_reason": str(error),
                    "generation_trace": generator.last_trace,
                    "generation_time_s": time.perf_counter() - generation_start,
                })
                records.append(record)
                _append_event(events_path, record)
                continue

            try:
                raw = simulator.run(scenario, run_seed)
                verification = verify_samples(
                    raw["samples"],
                    raw["collision"],
                    raw["completed"],
                    config["safety"],
                    collision_timestamp_s=raw.get("collision_timestamp_s"),
                    collision_timestamp_raw_s=raw.get("collision_timestamp_raw_s"),
                    simulation_start_timestamp_s=raw.get("simulation_start_timestamp_s"),
                    collision_events=raw.get("collision_events"),
                ).as_dict()
                feedback_object = build_feedback(
                    verification,
                    scenario.model_dump(),
                    config["safety"],
                )
                feedback = feedback_object.as_dict()
                record = dict(base)
                record.update({
                    "status": (
                        "completed" if verification["valid"] and verification["simulation_completed"]
                        else "invalid_completed" if verification["simulation_completed"]
                        else "simulation_incomplete"
                    ),
                    "scenario": scenario.model_dump(),
                    "verification": verification,
                    "structured_feedback": feedback,
                    "simulation": raw,
                    "generation_trace": list(selected_trace),
                    "selection": selection.as_dict(),
                    "feasibility": feasibility,
                    "duplicate_flag": duplicate,
                    "generation_time_s": time.perf_counter() - generation_start,
                })
                records.append(record)
                history.append(_history_record(scenario, verification))
                previous = scenario
                _append_event(events_path, record)
            except Exception as error:
                record = dict(base)
                record.update({
                    "status": "simulation_failed",
                    "failure_category": "carla_execution_or_verification_error",
                    "failure_type": type(error).__name__,
                    "failure_reason": str(error),
                    "scenario": scenario.model_dump(),
                    "generation_trace": list(selected_trace),
                    "selection": selection.as_dict(),
                    "feasibility": feasibility,
                })
                records.append(record)
                history.append(_history_record(scenario, None))
                previous = scenario
                feedback = build_feedback(
                    {"valid": False, "simulation_completed": False},
                    scenario.model_dump(),
                    config["safety"],
                    failure_reason=str(error),
                ).as_dict()
                _append_event(events_path, record)

    summary = _summarize(records, config, seeds)
    with (root / "pilot_summary.json").open("x", encoding="utf-8") as handle:
        json.dump(summary, handle, indent=2, allow_nan=False)
    return root


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--preflight-only", action="store_true")
    parser.add_argument("--run", action="store_true")
    args = parser.parse_args()
    if args.run == args.preflight_only:
        parser.error("Choose exactly one of --preflight-only or --run")
    config = _load_config(args.config.resolve())
    preflight = _preflight(config)
    print(json.dumps(preflight, indent=2))
    if args.preflight_only:
        return 0
    output = run_pilot(args.config.resolve(), config, preflight)
    print("G2V-V4 actual pilot records: {}".format(output))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
