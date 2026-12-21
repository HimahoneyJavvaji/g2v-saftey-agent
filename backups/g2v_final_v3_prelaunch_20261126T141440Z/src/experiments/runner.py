"""Run the six-method closed-loop scenario comparison."""

from __future__ import annotations

import csv
import hashlib
import json
import logging
import os
import random
import tempfile
import time
import traceback
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from src.carla_sim.simulator import CarlaSimulator
from src.carla_sim.world import map_names_match
from src.config_loader import (
    load_config,
    make_experiment_id,
    prepare_experiment,
    validate_attempt_ceiling,
    validate_experiment_seed,
)
from src.feedback.diagnosis import diagnose
from src.feedback.memory import ScenarioMemory
from src.llm.client import OllamaClient
from src.scenario.llm_generator import (
    CandidateGenerationError,
    GenerationDeadlineExceeded,
    LLMGenerator,
)
from src.scenario.mutation import mutation_guidance
from src.scenario.feedback_generator import (
    select_feedback_candidate_batch,
    select_initial_candidate_batch,
)
from src.scenario.random_generator import RandomGenerator
from src.scenario.search_only_generator import NumericSearchGenerator
from src.scenario.scenic_dsl_generator import ScenicDslGenerator
from src.scenario.chatscene_generator import ChatSceneInspiredGenerator
from src.scenario.schema import CutInScenario
from src.scenario.feasibility import (
    CANDIDATE_PROPOSALS_PER_ATTEMPT,
    evaluate_cut_in_feasibility,
)
from src.verification.safety_verifier import SafetyResult, verify_samples


LOGGER = logging.getLogger(__name__)


def _annotate_candidate_trace(
    method: str,
    attempt_index: int,
    trace: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """Attach the shared feasibility decision and attempt identity to proposals."""
    annotated = []
    for fallback_index, source in enumerate(trace):
        row = dict(source)
        candidate_index = int(row.get("candidate_index", fallback_index))
        row.update(
            {
                "method": method,
                "attempt_index": int(attempt_index),
                "candidate_index": candidate_index,
                "candidate_proposal_index": candidate_index,
                "candidate_proposal_budget": CANDIDATE_PROPOSALS_PER_ATTEMPT,
            }
        )
        scenario = row.get("scenario")
        if isinstance(scenario, dict):
            decision = evaluate_cut_in_feasibility(scenario)
            row.update(
                {
                    "scenario_parameters": decision["scenario_parameters"],
                    "predicted_gap_at_cut_in_m": decision[
                        "predicted_gap_at_cut_in_m"
                    ],
                    "minimum_required_gap_m": decision[
                        "minimum_required_gap_m"
                    ],
                    "kinematic_feasible": decision["feasible"],
                    "rejection_reason": decision["rejection_reason"],
                    "status": (
                        "accepted_feasible_candidate"
                        if decision["feasible"]
                        else "rejected_joint_kinematic_feasibility"
                    ),
                }
            )
        else:
            raw_candidate = row.get("raw_candidate_data")
            if isinstance(raw_candidate, dict):
                decision = evaluate_cut_in_feasibility(raw_candidate)
                row.update(
                    {
                        "scenario_parameters": decision["scenario_parameters"],
                        "predicted_gap_at_cut_in_m": decision[
                            "predicted_gap_at_cut_in_m"
                        ],
                        "minimum_required_gap_m": decision[
                            "minimum_required_gap_m"
                        ],
                        "kinematic_feasible": decision["feasible"],
                        "kinematic_rejection_reason": decision[
                            "rejection_reason"
                        ],
                        "rejection_reason": row.get("error")
                        or decision["rejection_reason"],
                    }
                )
            else:
                row.setdefault("scenario_parameters", None)
                row.setdefault("predicted_gap_at_cut_in_m", None)
                row.setdefault(
                    "rejection_reason",
                    row.get("error", "No schema-valid scenario was produced"),
                )
        annotated.append(row)
    return annotated


def _filter_feasible_candidates(
    candidates: List[CutInScenario],
    trace: List[Dict[str, Any]],
    method: str,
    attempt_index: int,
) -> Tuple[List[CutInScenario], List[Dict[str, Any]]]:
    """Annotate every proposal and retain only candidates passing the common gate."""
    trace = _annotate_candidate_trace(method, attempt_index, trace)
    traced_ids = {
        row.get("scenario", {}).get("scenario_id")
        for row in trace
        if isinstance(row.get("scenario"), dict)
    }
    for candidate_index, candidate in enumerate(candidates):
        scenario_data = candidate.model_dump()
        if scenario_data["scenario_id"] in traced_ids:
            continue
        trace.append(
            {
                "candidate_index": candidate_index,
                "status": "generated",
                "scenario": scenario_data,
            }
        )
    trace = _annotate_candidate_trace(method, attempt_index, trace)
    feasible_ids = {
        row.get("scenario", {}).get("scenario_id")
        for row in trace
        if row.get("kinematic_feasible") is True
        and isinstance(row.get("scenario"), dict)
    }
    return (
        [
            candidate
            for candidate in candidates
            if candidate.scenario_id in feasible_ids
        ],
        trace,
    )


class SpawnPairPoolConsistencyError(ValueError):
    """Raised when an experiment would mix validated CARLA spawn pools."""

    category = "spawn_pool_mismatch"

    def __init__(self, reason: str, diagnostics: Optional[Dict[str, Any]] = None):
        super().__init__(reason)
        self.reason = reason
        self.diagnostics = diagnostics or {}

    def as_dict(self) -> Dict[str, Any]:
        return {
            "category": self.category,
            "reason": self.reason,
            "diagnostics": self.diagnostics,
        }


class ExperimentRunner:
    def __init__(
        self,
        config: Dict[str, Any],
        experiment_id: Optional[str] = None,
        seed: Optional[int] = None,
        resume: bool = False,
        config_source: str = "config/config.yaml",
        experiment_role: str = "development",
    ) -> None:
        self.config = config
        self.attempt_ceiling = validate_attempt_ceiling(config)
        self.experiment_role = str(experiment_role).strip().lower()
        validate_experiment_seed(config, seed if seed is not None else config["experiment"]["random_seed"], experiment_role)

        self.seed = (
            seed
            if seed is not None
            else config["experiment"]["random_seed"]
        )

        self.experiment_id = experiment_id or make_experiment_id()
        self.resume = resume
        existing_root = Path("results/raw") / self.experiment_id
        self.metadata_path: Path
        if resume:
            if not existing_root.is_dir():
                raise FileNotFoundError(f"Cannot resume missing experiment: {existing_root}")
            archived_config = load_config(existing_root / "config.yaml")
            if archived_config != config:
                raise ValueError("Resume config differs from the archived experiment config")
            metadata = json.loads((existing_root / "metadata.json").read_text(encoding="utf-8"))
            if metadata.get("master_seed") != self.seed:
                raise ValueError("Resume master seed differs from the archived experiment seed")
            archived_role = metadata.get("experiment_role")
            if archived_role is not None and archived_role != self.experiment_role:
                raise ValueError("Resume experiment role differs from the archived experiment role")
            archived_ceiling = metadata.get("attempt_ceiling_per_method_seed")
            if (
                self.attempt_ceiling is not None
                and archived_ceiling != self.attempt_ceiling
            ):
                raise ValueError(
                    "Resume attempt ceiling differs from the archived experiment"
                )
            self.root = existing_root
            self.metadata_path = existing_root / "metadata.json"
            self.metadata = metadata
            if (
                self.attempt_ceiling is not None
                and (existing_root / "spawn_pair_pool.json").exists()
                and not metadata.get("spawn_pair_pools")
            ):
                raise ValueError(
                    "Cannot safely resume pilot: spawn-pair pool exists without "
                    "its archived metadata fingerprint"
                )
        else:
            if existing_root.exists():
                raise FileExistsError(f"Experiment already exists; use --resume: {existing_root}")
            self.root = prepare_experiment(config, self.experiment_id, config_source)
            self.metadata_path = self.root / "metadata.json"
            self.metadata = json.loads(
                self.metadata_path.read_text(encoding="utf-8")
            )
            self.metadata["master_seed"] = self.seed
            self.metadata["experiment_role"] = self.experiment_role
            self.metadata["attempt_ceiling_per_method_seed"] = (
                self.attempt_ceiling
            )
            self.metadata.setdefault("spawn_pair_pools", {})
            self._write_metadata_atomically()

        self.results_path = self.root / "results.csv"

        # Memory is initialized per method inside run(); methods must not
        # see each other's scenario histories in a controlled comparison.
        self.memory: Optional[ScenarioMemory] = None
        self.attempts_path = self.root / "attempts.csv"
        self.attempt_events_path = self.root / "attempt_events.jsonl"
        self.attempt_details_dir = self.root / "attempt_details"

        self.simulator = CarlaSimulator(
            config,
            on_spawn_pair_pool=self._persist_spawn_pair_pool,
        )

        self.fields = [
            "timestamp",
            "run_id",
            "method",
            "scenario_id",
            "seed",
            "master_seed",
            "scenario_type",
            "ego_speed_kmh",
            "npc_speed_kmh",
            "initial_distance_m",
            "cut_in_time_s",
            "traffic_density",
            "weather",
            "valid",
            "simulation_completed",
            "collision",
            "collision_callback_count",
            "collision_timestamp_s",
            "collision_timestamp_raw_s",
            "simulation_start_timestamp_s",
            "min_ttc_s",
            "min_ttc_timestamp_s",
            "min_ttc_metric",
            "min_cut_in_ttc_s",
            "min_cut_in_ttc_timestamp_s",
            "min_distance_m",
            "max_lane_deviation_m",
            "max_closing_speed_mps",
            "estimated_reaction_distance_m",
            "risk_level",
            "primary_issue",
            "simulation_duration_s",
            "wall_clock_time_s",
            "duplicate_flag",
            "llm_generation_success",
            "iteration",
            "fallback_used",
            "mean_ego_speed_actual_kmh",
            "mean_npc_speed_actual_kmh",
            "generation_time_s",
            "llm_retry_count",
            "ttc_status",
            "ttc_reason",
            "cut_in_ttc_status",
            "cut_in_ttc_reason",
            "min_bounding_box_clearance_m",
            "bounding_box_clearance_status",
            "bounding_box_overlap_observed",
            "predicted_future_overlap_observed",
            "predicted_overlap_at_t0_observed",
            "cut_in_completed",
            "lane_transition_status",
            "maneuver_status",
            "maneuver_start_s",
            "maneuver_failure_reason",
            "lane_transition_start_s",
            "lane_transition_reached_s",
            "target_npc_lane_id",
            "mean_absolute_ego_speed_error_kmh",
            "mean_absolute_npc_speed_error_kmh",
            "generator_metadata",
            "spawn_pair_id",
            "spawn_pair_pool_id",
        ]

    def _record(
        self,
        method: str,
        scenario: Any,
        run_seed: int,
        result: SafetyResult,
        wall_clock: float,
        duplicate: bool,
        llm_success: bool,
        iteration: int,
        fallback_used: bool = False,
        samples: Optional[List[Dict[str, float]]] = None,
        generation_time_s: float = float("nan"),
        llm_retry_count: int = 0,
        feedback_used: Optional[Dict[str, Any]] = None,
        generator_metadata: Optional[Dict[str, Any]] = None,
        attempt_details: Optional[Dict[str, Any]] = None,
        spawn_pair_id: Optional[str] = None,
        spawn_pair_pool: Optional[Dict[str, Any]] = None,
    ) -> None:
        parameters = scenario.model_dump()

        row = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "run_id": (
                f"{self.experiment_id}-{method}-{iteration}"
            ),
            "method": method,
            "scenario_id": scenario.scenario_id,
            "seed": run_seed,
            "master_seed": self.seed,
            **{
                key: parameters[key]
                for key in (
                    "scenario_type",
                    "ego_speed_kmh",
                    "npc_speed_kmh",
                    "initial_distance_m",
                    "cut_in_time_s",
                    "traffic_density",
                    "weather",
                )
            },
            **result.as_dict(),
            "simulation_duration_s": parameters[
                "simulation_duration_s"
            ],
            "wall_clock_time_s": wall_clock,
            "duplicate_flag": duplicate,
            "llm_generation_success": llm_success,
            "iteration": iteration,
            "fallback_used": fallback_used,
            "mean_ego_speed_actual_kmh": (
                sum(sample["ego_speed_kmh_actual"] for sample in (samples or []) if "ego_speed_kmh_actual" in sample)
                / max(1, sum(1 for sample in (samples or []) if "ego_speed_kmh_actual" in sample))
                if any("ego_speed_kmh_actual" in sample for sample in (samples or [])) else float("nan")
            ),
            "mean_npc_speed_actual_kmh": (
                sum(sample["npc_speed_kmh_actual"] for sample in (samples or []) if "npc_speed_kmh_actual" in sample)
                / max(1, sum(1 for sample in (samples or []) if "npc_speed_kmh_actual" in sample))
                if any("npc_speed_kmh_actual" in sample for sample in (samples or [])) else float("nan")
            ),
            "generation_time_s": generation_time_s,
            "llm_retry_count": llm_retry_count,
            "generator_metadata": json.dumps(generator_metadata or {}, sort_keys=True),
            "spawn_pair_id": spawn_pair_id,
            "spawn_pair_pool_id": (
                spawn_pair_pool.get("pool_id")
                if isinstance(spawn_pair_pool, dict)
                else None
            ),
        }

        new_file = not self.results_path.exists()
        fieldnames = self.fields
        write_header = new_file
        if not new_file:
            with self.results_path.open(
                "r",
                newline="",
                encoding="utf-8",
            ) as existing_handle:
                existing_fieldnames = next(csv.reader(existing_handle), [])
            if existing_fieldnames:
                if existing_fieldnames != self.fields:
                    LOGGER.warning(
                        "Appending with the existing results.csv schema; "
                        "new verification fields remain in the per-run JSON"
                    )
                fieldnames = existing_fieldnames
            else:
                write_header = True

        with self.results_path.open(
            "a",
            newline="",
            encoding="utf-8",
        ) as handle:
            writer = csv.DictWriter(
                handle,
                fieldnames=fieldnames,
                extrasaction="ignore",
            )

            if write_header:
                writer.writeheader()

            writer.writerow(row)

        (self.root / f"{row['run_id']}.json").write_text(
            json.dumps(
                {
                    "scenario": parameters,
                    "verification": result.as_dict(),
                    "observed_speed_summary": {
                        "mean_ego_speed_actual_kmh": row["mean_ego_speed_actual_kmh"],
                        "mean_npc_speed_actual_kmh": row["mean_npc_speed_actual_kmh"],
                    },
                    "feedback_used": feedback_used,
                    "simulation_samples": samples or [],
                    "generation_time_s": generation_time_s,
                    "llm_retry_count": llm_retry_count,
                    "generator_metadata": generator_metadata or {},
                    "attempt_details": attempt_details or {},
                    "spawn_pair_id": spawn_pair_id,
                    "spawn_pair_pool": spawn_pair_pool or {},
                },
                indent=2,
                default=str,
                allow_nan=False,
            ),
            encoding="utf-8",
        )

        assert self.memory is not None
        self.memory.append(
            {
                "scenario_id": scenario.scenario_id,
                "method": method,
                "run_id": row["run_id"],
                "attempt_status": (
                    "completed"
                    if result.simulation_completed and result.valid
                    else "invalid_scenario"
                    if result.simulation_completed
                    else "simulation_incomplete"
                ),
                "parameters": parameters,
                **result.as_dict(),
            }
        )

    def _record_attempt(
        self, method: str, iteration: int, run_seed: int, status: str,
        failure_stage: str = "", error: str = "", run_id: str = "",
        generation_time_s: float = float("nan"), llm_retry_count: int = 0,
        fallback_used: bool = False, llm_generation_success: bool = False,
        failure_category: str = "", failure_reason: str = "",
    ) -> None:
        row = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "experiment_id": self.experiment_id, "method": method,
            "iteration": iteration, "seed": run_seed, "status": status,
            "failure_stage": failure_stage, "error": error[:1000], "run_id": run_id,
            "master_seed": self.seed,
            "generation_time_s": generation_time_s,
            "llm_retry_count": llm_retry_count,
            "fallback_used": fallback_used,
            "llm_generation_success": llm_generation_success,
            "failure_category": failure_category,
            "failure_reason": failure_reason[:1000],
        }
        new_file = not self.attempts_path.exists()
        fieldnames = list(row)
        if not new_file:
            with self.attempts_path.open(
                "r",
                newline="",
                encoding="utf-8",
            ) as existing_handle:
                fieldnames = next(csv.reader(existing_handle), fieldnames)
            if not fieldnames:
                fieldnames = list(row)
        with self.attempts_path.open("a", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(
                handle,
                fieldnames=fieldnames,
                extrasaction="ignore",
            )
            if new_file:
                writer.writeheader()
            writer.writerow(row)

    def _persist_attempt_detail(
        self,
        method: str,
        iteration: int,
        run_seed: int,
        payload: Dict[str, Any],
    ) -> None:
        self.attempt_details_dir.mkdir(parents=True, exist_ok=True)
        run_id = f"{self.experiment_id}-{method}-{iteration}"
        path = self.attempt_details_dir / f"{run_id}.json"
        detail = {
            "experiment_id": self.experiment_id,
            "run_id": run_id,
            "method": method,
            "iteration": iteration,
            "run_seed": run_seed,
            "master_seed": self.seed,
            "updated_at": datetime.now(timezone.utc).isoformat(),
            **payload,
        }
        temporary_path = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                newline="",
                dir=str(self.attempt_details_dir),
                prefix=f"{run_id}-",
                suffix=".tmp",
                delete=False,
            ) as handle:
                temporary_path = Path(handle.name)
                json.dump(
                    detail,
                    handle,
                    indent=2,
                    default=str,
                    allow_nan=False,
                )
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(str(temporary_path), str(path))
        finally:
            if temporary_path is not None and temporary_path.exists():
                temporary_path.unlink()

    def _write_metadata_atomically(self) -> None:
        temporary_path = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                newline="",
                dir=str(self.root),
                prefix="metadata-",
                suffix=".tmp",
                delete=False,
            ) as handle:
                temporary_path = Path(handle.name)
                json.dump(self.metadata, handle, indent=2, allow_nan=False)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(str(temporary_path), str(self.metadata_path))
        finally:
            if temporary_path is not None and temporary_path.exists():
                temporary_path.unlink()

    def _persist_spawn_pair_pool(
        self,
        spawn_pair_pool: Optional[Dict[str, Any]],
    ) -> None:
        if not isinstance(spawn_pair_pool, dict):
            return
        map_name = str(spawn_pair_pool.get("map_name", ""))
        pool_id = str(spawn_pair_pool.get("pool_id", ""))
        fingerprint = spawn_pair_pool.get("fingerprint")
        if not map_name or not pool_id or not isinstance(fingerprint, dict):
            raise ValueError(
                "CARLA returned incomplete spawn-pair pool ID/fingerprint metadata"
            )
        if not map_names_match(map_name, self.config["carla"]["town"]):
            raise SpawnPairPoolConsistencyError(
                "Spawn-pair pool map {!r} does not match configured map {!r}".format(
                    map_name,
                    self.config["carla"]["town"],
                ),
                {"spawn_pair_pool": spawn_pair_pool},
            )
        fingerprint_id = hashlib.sha256(
            json.dumps(fingerprint, sort_keys=True).encode("utf-8")
        ).hexdigest()[:16]
        if fingerprint_id != pool_id:
            raise SpawnPairPoolConsistencyError(
                "Spawn-pair pool fingerprint does not match its pool ID",
                {
                    "spawn_pair_pool": spawn_pair_pool,
                    "calculated_pool_id": fingerprint_id,
                },
            )

        path = self.root / "spawn_pair_pool.json"
        payload = (
            json.loads(path.read_text(encoding="utf-8"))
            if path.exists()
            else {"configured_map": self.config["carla"]["town"], "pools": {}}
        )
        if not map_names_match(
            payload.get("configured_map", ""),
            self.config["carla"]["town"],
        ):
            raise SpawnPairPoolConsistencyError(
                "Persisted spawn-pair pool map differs from configuration"
            )

        pools = payload.setdefault("pools", {})
        if any(
            not map_names_match(name, self.config["carla"]["town"])
            for name in pools
        ):
            raise SpawnPairPoolConsistencyError(
                "Experiment output already contains a different spawn-pair map"
            )
        key = (
            self.config["carla"]["town"]
            .replace("\\", "/")
            .rstrip("/")
            .split("/")[-1]
        )
        metadata_pools = self.metadata.setdefault("spawn_pair_pools", {})
        if not isinstance(metadata_pools, dict):
            raise ValueError("Experiment spawn-pair pool metadata is malformed")
        if any(
            not map_names_match(name, self.config["carla"]["town"])
            for name in metadata_pools
        ):
            raise SpawnPairPoolConsistencyError(
                "Experiment metadata already contains a different spawn-pair map",
                {"spawn_pair_pool": spawn_pair_pool},
            )
        if fingerprint.get("map_name") != key:
            raise SpawnPairPoolConsistencyError(
                "Spawn-pair fingerprint map does not match the configured map",
                {"spawn_pair_pool": spawn_pair_pool},
            )
        archived = metadata_pools.get(key)
        if archived is not None and (
            archived.get("pool_id") != pool_id
            or archived.get("fingerprint") != fingerprint
        ):
            raise SpawnPairPoolConsistencyError(
                "Spawn-pair pool changed from archived ID/fingerprint "
                "{!r} to {!r}; refusing before actor spawning".format(
                    archived.get("pool_id"),
                    pool_id,
                ),
                {
                    "spawn_pair_pool": spawn_pair_pool,
                    "archived_pool_id": archived.get("pool_id"),
                    "current_pool_id": pool_id,
                },
            )
        prior = pools.get(key)
        if prior is not None and (
            prior.get("pool_id") != pool_id
            or (
                prior.get("fingerprint") is not None
                and prior.get("fingerprint") != fingerprint
            )
        ):
            raise SpawnPairPoolConsistencyError(
                "Validated CARLA spawn-pair pool changed during the experiment",
                {
                    "spawn_pair_pool": spawn_pair_pool,
                    "archived_pool_id": prior.get("pool_id"),
                    "current_pool_id": pool_id,
                },
            )
        pool_file_needs_update = prior is None
        if prior is not None and prior.get("fingerprint") is None:
            prior["fingerprint"] = fingerprint
            pool_file_needs_update = True
        if archived is None:
            metadata_pools[key] = spawn_pair_pool
            self._write_metadata_atomically()
        if not pool_file_needs_update:
            return

        pools[key] = spawn_pair_pool
        temporary_path = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                newline="",
                dir=str(self.root),
                prefix="spawn-pair-pool-",
                suffix=".tmp",
                delete=False,
            ) as handle:
                temporary_path = Path(handle.name)
                json.dump(payload, handle, indent=2, allow_nan=False)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(str(temporary_path), str(path))
        finally:
            if temporary_path is not None and temporary_path.exists():
                temporary_path.unlink()

    def _record_attempt_event(
        self, method: str, iteration: int, run_seed: int, event: str,
        stage: str = "", status: str = "",
    ) -> None:
        row = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "experiment_id": self.experiment_id,
            "master_seed": self.seed,
            "method": method,
            "iteration": iteration,
            "run_seed": run_seed,
            "run_id": f"{self.experiment_id}-{method}-{iteration}",
            "event": event,
            "stage": stage,
            "status": status,
        }
        with self.attempt_events_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(row, allow_nan=False) + "\n")
            handle.flush()
            os.fsync(handle.fileno())

    def _recover_interrupted_attempts(self, method: str) -> None:
        if not self.attempt_events_path.exists():
            return
        starts = {}
        finished = set()
        with self.attempt_events_path.open(encoding="utf-8") as handle:
            for line in handle:
                if not line.strip():
                    continue
                event = json.loads(line)
                if event["method"] != method:
                    continue
                key = (method, int(event["iteration"]))
                if event["event"] == "started":
                    starts[key] = event
                elif event["event"] == "finished":
                    finished.add(key)

        attempts = {}
        if self.attempts_path.exists():
            with self.attempts_path.open(newline="", encoding="utf-8") as handle:
                for row in csv.DictReader(handle):
                    attempts[(row["method"], int(row["iteration"]))] = row

        results = {}
        if self.results_path.exists():
            with self.results_path.open(newline="", encoding="utf-8") as handle:
                for row in csv.DictReader(handle):
                    results[(row["method"], int(row["iteration"]))] = row

        for key, event in starts.items():
            if key in finished or key in attempts:
                continue
            recovered_result = results.get(key)
            status = "completed_recovered" if recovered_result is not None else "interrupted"
            self._record_attempt(
                method, int(event["iteration"]), int(event["run_seed"]), status,
                failure_stage=event.get("stage", ""),
                error="Recovered after process interruption" if status == "interrupted" else "Result persisted before attempt finalization",
                run_id=event["run_id"],
                fallback_used=(recovered_result or {}).get("fallback_used", "False").lower() == "true",
                llm_generation_success=(recovered_result or {}).get("llm_generation_success", "False").lower() == "true",
                failure_category=(
                    "process_interruption" if status == "interrupted" else ""
                ),
                failure_reason=(
                    "Process stopped before the attempt was finalized"
                    if status == "interrupted"
                    else ""
                ),
            )
            detail_path = self.attempt_details_dir / f"{event['run_id']}.json"
            prior_detail = (
                json.loads(detail_path.read_text(encoding="utf-8"))
                if detail_path.exists()
                else {}
            )
            prior_detail.update(
                {
                    "status": status,
                    "stage": event.get("stage", ""),
                    "failure": (
                        {
                            "stage": event.get("stage", ""),
                            "category": "process_interruption",
                            "reason": "Process stopped before the attempt was finalized",
                        }
                        if status == "interrupted"
                        else None
                    ),
                }
            )
            self._persist_attempt_detail(
                method,
                int(event["iteration"]),
                int(event["run_seed"]),
                prior_detail,
            )
            self._record_attempt_event(
                method, int(event["iteration"]), int(event["run_seed"]),
                "finished", event.get("stage", ""), status,
            )

    def _validate_attempt_budget(
        self,
        method: str,
        runs: int,
        target_completed: Optional[int],
    ) -> None:
        if int(runs) < 1:
            raise ValueError("runs must be positive")
        if target_completed is not None and int(target_completed) < 1:
            raise ValueError("target_completed must be positive")
        if self.attempt_ceiling is None:
            return
        if int(runs) > self.attempt_ceiling:
            raise ValueError(
                "Requested {} attempts for {}; configured per-method/seed "
                "ceiling is {}".format(runs, method, self.attempt_ceiling)
            )
        if (
            target_completed is not None
            and int(target_completed) > self.attempt_ceiling
        ):
            raise ValueError(
                "Requested completion target {} exceeds the per-method/seed "
                "attempt ceiling {}".format(
                    target_completed,
                    self.attempt_ceiling,
                )
            )

        indices = set()
        if self.attempts_path.exists():
            with self.attempts_path.open(newline="", encoding="utf-8") as handle:
                indices.update(
                    int(row["iteration"])
                    for row in csv.DictReader(handle)
                    if row["method"] == method
                )
        if self.attempt_events_path.exists():
            with self.attempt_events_path.open(encoding="utf-8") as handle:
                for line in handle:
                    if not line.strip():
                        continue
                    event = json.loads(line)
                    if event.get("method") == method:
                        indices.add(int(event["iteration"]))
        if self.results_path.exists():
            with self.results_path.open(newline="", encoding="utf-8") as handle:
                indices.update(
                    int(row["iteration"])
                    for row in csv.DictReader(handle)
                    if row.get("method") == method and row.get("iteration")
                )
        run_prefix = "{}-{}-".format(self.experiment_id, method)
        for directory in (
            self.attempt_details_dir,
            self.root / "failed_attempts",
        ):
            if not directory.is_dir():
                continue
            for detail_path in directory.glob(run_prefix + "*.json"):
                suffix = detail_path.stem[len(run_prefix):]
                if suffix.isdigit():
                    indices.add(int(suffix))
        invalid = sorted(
            index
            for index in indices
            if index < 0 or index >= self.attempt_ceiling
        )
        if invalid:
            raise ValueError(
                "Existing or interrupted attempt indices {} for {} exceed "
                "the configured ceiling 0..{}".format(
                    invalid,
                    method,
                    self.attempt_ceiling - 1,
                )
            )

    def _generation_deadline_seconds(self, method: str) -> Optional[float]:
        if method == "proposed":
            value = self.config.get("improved_proposed", {}).get(
                "per_attempt_generation_timeout_s"
            )
        elif method in {"llm_only", "scenic_dsl"}:
            method_deadlines = self.config.get("ollama", {}).get(
                "generation_deadline_seconds_by_method",
                {},
            )
            value = method_deadlines.get(method)
            if value is None:
                value = float(self.config["ollama"]["timeout_seconds"]) * (
                    int(self.config["ollama"]["max_retries"]) + 1
                )
        else:
            return None
        if value is None:
            return None
        deadline = float(value)
        if deadline <= 0.0:
            raise ValueError(
                "Generation deadline for {} must be positive".format(method)
            )
        return deadline

    def _restore_state(self, method: str) -> Any:
        if not self.results_path.exists():
            return None, None, None
        with self.results_path.open(newline="", encoding="utf-8") as handle:
            rows = [
                row
                for row in csv.DictReader(handle)
                if row["method"] == method
                and row.get("simulation_completed", "False").lower() == "true"
                and row.get("valid", "False").lower() == "true"
            ]
        if not rows:
            return None, None, None
        payload_path = self.root / f"{rows[-1]['run_id']}.json"
        payload = json.loads(payload_path.read_text(encoding="utf-8"))
        scenario = CutInScenario(**payload["scenario"])
        result = SafetyResult(**payload["verification"])
        duplicate = rows[-1].get("duplicate_flag", "False").lower() == "true"
        diagnosis = (
            diagnose(result, self.config, duplicate, scenario.model_dump())
            if method == "proposed"
            else None
        )
        return scenario, result.as_dict(), diagnosis

    def run(
        self,
        method: str,
        runs: int,
        target_completed: Optional[int] = None,
    ) -> None:
        self._validate_attempt_budget(method, runs, target_completed)
        method_started = time.perf_counter()
        self._recover_interrupted_attempts(method)
        # Isolate novelty/history by method so --method all is a fair comparison.
        self.memory = ScenarioMemory(
            self.root / f"scenario_memory_{method}.jsonl",
            self.config,
            self.config["safety"]["similarity_threshold"],
        )
        rng = random.Random(self.seed)

        random_generator = RandomGenerator(
            self.config,
            self.seed,
        )
        search_generator = (
            NumericSearchGenerator(self.config, self.seed)
            if method == "search_only"
            else None
        )

        llm_generator: Optional[LLMGenerator] = None

        # ---------------------------------------------------------
        # LLM generator setup
        # ---------------------------------------------------------
        if method in {"llm_only", "scenic_dsl", "proposed"}:
            client = OllamaClient(
                self.config["ollama"]["host"],
                self.config["ollama"]["model"],
                self.config["ollama"]["timeout_seconds"],
            )

            if method == "llm_only":
                # IMPORTANT:
                # LLM-only is an independent baseline.
                # It must not use scenario memory to reject candidates.
                llm_generator = LLMGenerator(
                    client,
                    self.config,
                    memory=None,
                )

            else:
                # Proposed method receives recent history explicitly
                # through the prompt.
                #
                # Duplicate candidates are NOT rejected before
                # redundancy is measured.
                llm_generator = LLMGenerator(
                    client,
                    self.config,
                    memory=None,
                )
            llm_generator.generation_deadline_seconds = (
                self._generation_deadline_seconds(method)
            )

        previous_scenario, verification, diagnosis = (
            self._restore_state(method) if self.resume else (None, None, None)
        )
        terminal_attempts = set()
        if self.attempts_path.exists():
            with self.attempts_path.open(newline="", encoding="utf-8") as handle:
                terminal_attempts = {
                    int(row["iteration"])
                    for row in csv.DictReader(handle)
                    if row["method"] == method
                }

        completed = 0
        valid_completed = 0
        invalid = 0
        failed = 0
        if self.results_path.exists():
            with self.results_path.open(newline="", encoding="utf-8") as handle:
                for row in csv.DictReader(handle):
                    if row["method"] != method:
                        continue
                    simulation_completed = row.get("simulation_completed", "False").lower() == "true"
                    valid_result = row.get("valid", "False").lower() == "true"
                    if simulation_completed:
                        completed += 1
                        if valid_result:
                            valid_completed += 1
                        else:
                            invalid += 1

        # ---------------------------------------------------------
        # Experiment loop
        # ---------------------------------------------------------
        for iteration in range(runs):
            run_seed = rng.randrange(2**31)
            if target_completed is not None and valid_completed >= target_completed:
                break
            if iteration in terminal_attempts:
                if method == "random":
                    random_generator.generate()
                elif method == "search_only" and previous_scenario is None:
                    assert search_generator is not None
                    search_generator.generate(None, None, iteration)
                continue

            scenario: Optional[CutInScenario] = None
            llm_success = False
            fallback_used = False
            feedback_used: Optional[Dict[str, Any]] = None
            generation_started = time.perf_counter()
            generation_time_s = float("nan")
            llm_retry_count = 0
            generator_metadata: Optional[Dict[str, Any]] = None
            attempt_detail: Dict[str, Any] = {
                "status": "in_progress",
                "stage": "generation",
                "candidate_generation": [],
                "selected_scenario": None,
                "feedback_used": None,
                "generator_metadata": {},
                "generation_policy": {
                    "candidate_proposal_budget_per_attempt": (
                        CANDIDATE_PROPOSALS_PER_ATTEMPT
                    ),
                    "candidate_proposals_used": 0,
                    "max_carla_simulations_per_attempt": 1,
                    "kinematic_constraint": (
                        "predicted_gap_at_cut_in_m > 2.0"
                    ),
                },
            }

            def persist_candidate_trace(trace: List[Dict[str, Any]]) -> None:
                annotated = _annotate_candidate_trace(
                    method,
                    iteration,
                    trace,
                )
                attempt_detail["candidate_generation"] = annotated
                attempt_detail["generation_policy"][
                    "candidate_proposals_used"
                ] = len(annotated)
                self._persist_attempt_detail(
                    method,
                    iteration,
                    run_seed,
                    attempt_detail,
                )

            def collect_method_candidates(propose_one: Any) -> Tuple[
                List[CutInScenario],
                List[CutInScenario],
                List[Dict[str, Any]],
            ]:
                proposals: List[CutInScenario] = []
                trace: List[Dict[str, Any]] = []
                for candidate_index in range(
                    CANDIDATE_PROPOSALS_PER_ATTEMPT
                ):
                    try:
                        candidate, proposal_metadata = propose_one(
                            candidate_index
                        )
                    except Exception as exc:
                        trace.append(
                            {
                                "candidate_index": candidate_index,
                                "status": "proposal_generation_failed",
                                "error_type": type(exc).__name__,
                                "error": str(exc),
                                "rejection_reason": (
                                    "Proposal generation failed: {}".format(exc)
                                ),
                            }
                        )
                        trace = _annotate_candidate_trace(
                            method,
                            iteration,
                            trace,
                        )
                        attempt_detail["candidate_generation"] = trace
                        attempt_detail["generation_policy"][
                            "candidate_proposals_used"
                        ] = len(trace)
                        self._persist_attempt_detail(
                            method,
                            iteration,
                            run_seed,
                            attempt_detail,
                        )
                        continue
                    proposals.append(candidate)
                    row = {
                        "candidate_index": candidate_index,
                        "status": "generated",
                        "scenario": candidate.model_dump(),
                    }
                    if proposal_metadata:
                        row["generator_metadata"] = proposal_metadata
                    trace = _annotate_candidate_trace(
                        method,
                        iteration,
                        trace + [row],
                    )
                    attempt_detail["candidate_generation"] = trace
                    attempt_detail["generation_policy"][
                        "candidate_proposals_used"
                    ] = len(trace)
                    self._persist_attempt_detail(
                        method,
                        iteration,
                        run_seed,
                        attempt_detail,
                    )
                feasible, trace = _filter_feasible_candidates(
                    proposals,
                    trace,
                    method,
                    iteration,
                )
                attempt_detail["candidate_generation"] = trace
                self._persist_attempt_detail(
                    method,
                    iteration,
                    run_seed,
                    attempt_detail,
                )
                return proposals, feasible, trace

            result_recorded = False
            stage = "generation"
            self._persist_attempt_detail(
                method,
                iteration,
                run_seed,
                attempt_detail,
            )
            self._record_attempt_event(method, iteration, run_seed, "started", stage)

            try:
                # -------------------------------------------------
                # Generate scenario
                # -------------------------------------------------

                if method == "random":
                    proposals, feasible_candidates, generation_trace = (
                        collect_method_candidates(
                            lambda _candidate_index: (
                                random_generator.generate(),
                                {},
                            )
                        )
                    )
                    if not feasible_candidates:
                        raise CandidateGenerationError(
                            "No random proposal passed joint kinematic feasibility",
                            generation_trace,
                            category="joint_kinematic_feasibility_failure",
                        )
                    scenario = feasible_candidates[0]
                    generator_metadata = {
                        "candidate_proposal_budget": CANDIDATE_PROPOSALS_PER_ATTEMPT,
                        "candidate_proposals_generated": len(proposals),
                        "selection_policy": "first_feasible_in_proposal_order",
                    }

                elif method == "llm_only":

                    if llm_generator is None:
                        raise RuntimeError(
                            "LLM generator was not initialized."
                        )

                    # Independent LLM baseline.
                    proposals, generation_trace = llm_generator.generate_candidates(
                        limit=CANDIDATE_PROPOSALS_PER_ATTEMPT,
                        on_trace_update=persist_candidate_trace
                    )
                    feasible_candidates, generation_trace = (
                        _filter_feasible_candidates(
                            proposals,
                            generation_trace,
                            method,
                            iteration,
                        )
                    )
                    attempt_detail["candidate_generation"] = generation_trace
                    self._persist_attempt_detail(
                        method, iteration, run_seed, attempt_detail
                    )
                    if not feasible_candidates:
                        raise CandidateGenerationError(
                            "No independent LLM proposal passed joint kinematic feasibility",
                            generation_trace,
                            category="joint_kinematic_feasibility_failure",
                        )
                    scenario = feasible_candidates[0]
                    generator_metadata = {
                        "candidate_proposal_budget": CANDIDATE_PROPOSALS_PER_ATTEMPT,
                        "candidate_proposals_generated": len(proposals),
                        "selection_policy": "first_feasible_in_proposal_order",
                    }

                    llm_success = True

                elif method == "search_only":
                    if search_generator is None:
                        raise RuntimeError("Numeric search generator was not initialized")
                    numeric_feedback = (
                        {
                            key: verification.get(key)
                            for key in (
                                "simulation_completed",
                                "valid",
                                "collision",
                                "min_ttc_s",
                                "min_cut_in_ttc_s",
                                "min_distance_m",
                                "max_closing_speed_mps",
                            )
                        }
                        if isinstance(verification, dict)
                        else None
                    )
                    feedback_used = (
                        {"numeric_verification": numeric_feedback}
                        if numeric_feedback is not None
                        else None
                    )
                    attempt_detail["feedback_used"] = feedback_used
                    self._persist_attempt_detail(
                        method,
                        iteration,
                        run_seed,
                        attempt_detail,
                    )
                    proposals, feasible_candidates, generation_trace = (
                        collect_method_candidates(
                            lambda candidate_index: search_generator.generate(
                                previous_scenario,
                                numeric_feedback,
                                iteration + candidate_index,
                            )
                        )
                    )
                    if not feasible_candidates:
                        raise CandidateGenerationError(
                            "No search-only proposal passed joint kinematic feasibility",
                            generation_trace,
                            category="joint_kinematic_feasibility_failure",
                        )
                    scenario = feasible_candidates[0]
                    selected_index = next(
                        index
                        for index, candidate in enumerate(proposals)
                        if candidate.scenario_id == scenario.scenario_id
                    )
                    selected_trace = next(
                        row
                        for row in generation_trace
                        if row.get("scenario", {}).get("scenario_id")
                        == scenario.scenario_id
                    )
                    generator_metadata = {
                        **selected_trace.get("generator_metadata", {}),
                        "candidate_proposal_budget": CANDIDATE_PROPOSALS_PER_ATTEMPT,
                        "candidate_proposals_generated": len(proposals),
                        "selected_proposal_index": selected_index,
                        "selection_policy": "first_feasible_in_proposal_order",
                    }

                elif method == "scenic_dsl":
                    if llm_generator is None:
                        raise RuntimeError("LLM generator was not initialized.")
                    proposals, generation_trace = llm_generator.generate_candidates(
                        limit=CANDIDATE_PROPOSALS_PER_ATTEMPT,
                        on_trace_update=persist_candidate_trace,
                    )
                    feasible_candidates, generation_trace = (
                        _filter_feasible_candidates(
                            proposals,
                            generation_trace,
                            method,
                            iteration,
                        )
                    )
                    scenic_generator = ScenicDslGenerator(self.config, run_seed)
                    adapted_candidates = []
                    adapted_metadata = []
                    for candidate_index, candidate in enumerate(feasible_candidates):
                        try:
                            adapted, metadata = scenic_generator.from_candidate(
                                candidate
                            )
                            decision = evaluate_cut_in_feasibility(
                                adapted.model_dump()
                            )
                            trace_index = next(
                                index
                                for index, row in enumerate(generation_trace)
                                if row.get("scenario", {}).get("scenario_id")
                                == candidate.scenario_id
                            )
                            if not decision["feasible"]:
                                generation_trace[trace_index].update(
                                    {
                                        "status": "rejected_after_scenic_adaptation",
                                        "adapted_scenario_parameters": decision[
                                            "scenario_parameters"
                                        ],
                                        "predicted_gap_at_cut_in_m": decision[
                                            "predicted_gap_at_cut_in_m"
                                        ],
                                        "rejection_reason": decision[
                                            "rejection_reason"
                                        ],
                                    }
                                )
                                continue
                            adapted_candidates.append(adapted)
                            adapted_metadata.append(metadata)
                        except Exception as exc:
                            trace_index = next(
                                index
                                for index, row in enumerate(generation_trace)
                                if row.get("scenario", {}).get("scenario_id")
                                == candidate.scenario_id
                            )
                            generation_trace[trace_index].update(
                                {
                                    "status": "rejected_scenic_dsl_adaptation",
                                    "rejection_reason": str(exc),
                                }
                            )
                    attempt_detail["candidate_generation"] = generation_trace
                    self._persist_attempt_detail(
                        method, iteration, run_seed, attempt_detail
                    )
                    if not adapted_candidates:
                        raise CandidateGenerationError(
                            "No Scenic-inspired proposal passed DSL adaptation and joint kinematic feasibility",
                            generation_trace,
                            category="joint_kinematic_feasibility_failure",
                        )
                    scenario = adapted_candidates[0]
                    generator_metadata = {
                        **adapted_metadata[0],
                        "candidate_proposal_budget": CANDIDATE_PROPOSALS_PER_ATTEMPT,
                        "candidate_proposals_generated": len(proposals),
                        "selection_policy": "first_feasible_in_proposal_order",
                    }
                    llm_success = True

                elif method == "chatscene":
                    chatscene_generator = ChatSceneInspiredGenerator(
                        self.config, run_seed
                    )
                    proposals, feasible_candidates, generation_trace = (
                        collect_method_candidates(
                            lambda _candidate_index: chatscene_generator.generate()
                        )
                    )
                    if not feasible_candidates:
                        raise CandidateGenerationError(
                            "No ChatScene-inspired proposal passed joint kinematic feasibility",
                            generation_trace,
                            category="joint_kinematic_feasibility_failure",
                        )
                    scenario = feasible_candidates[0]
                    selected_index = next(
                        row.get("candidate_index", index)
                        for index, row in enumerate(generation_trace)
                        if row.get("scenario", {}).get("scenario_id")
                        == scenario.scenario_id
                    )
                    generator_metadata = {
                        **next(
                            row
                            for row in generation_trace
                            if row.get("scenario", {}).get("scenario_id")
                            == scenario.scenario_id
                        ).get("generator_metadata", {}),
                        "candidate_proposal_budget": CANDIDATE_PROPOSALS_PER_ATTEMPT,
                        "candidate_proposals_generated": len(proposals),
                        "selection_policy": "first_feasible_in_proposal_order",
                    }

                elif method == "proposed":

                    if llm_generator is None:
                        raise RuntimeError(
                            "LLM generator was not initialized."
                        )
                    recent_history = self.memory.records[
                        -self.config["experiment"]["recent_history_size"]:
                    ]
                    if previous_scenario is not None and diagnosis is not None:
                        guidance = mutation_guidance(diagnosis, self.config)
                        diagnosis_payload = diagnosis.as_dict()
                        diagnosis_payload["mutation_guidance"] = guidance.as_dict()
                        feedback_used = {
                            "previous_scenario": previous_scenario.model_dump(),
                            "verification": verification,
                            "diagnosis": diagnosis_payload,
                            "recent_archive": recent_history,
                        }
                        attempt_detail["feedback_used"] = feedback_used
                        self._persist_attempt_detail(
                            method,
                            iteration,
                            run_seed,
                            attempt_detail,
                        )
                        candidates, generation_trace = llm_generator.generate_candidates(
                            limit=CANDIDATE_PROPOSALS_PER_ATTEMPT,
                            history=recent_history,
                            previous=previous_scenario.model_dump(),
                            verification=verification,
                            diagnosis=diagnosis_payload,
                            on_trace_update=persist_candidate_trace,
                        )
                        attempt_detail["candidate_generation"] = generation_trace
                        self._persist_attempt_detail(
                            method,
                            iteration,
                            run_seed,
                            attempt_detail,
                        )
                    else:
                        candidates, generation_trace = llm_generator.generate_candidates(
                            limit=CANDIDATE_PROPOSALS_PER_ATTEMPT,
                            history=recent_history,
                            on_trace_update=persist_candidate_trace,
                        )
                    candidates, generation_trace = _filter_feasible_candidates(
                        candidates,
                        generation_trace,
                        method,
                        iteration,
                    )
                    attempt_detail["candidate_generation"] = generation_trace
                    self._persist_attempt_detail(
                        method,
                        iteration,
                        run_seed,
                        attempt_detail,
                    )
                    if not candidates:
                        raise CandidateGenerationError(
                            "No Proposed G2V candidate passed joint kinematic feasibility",
                            generation_trace,
                            category="joint_kinematic_feasibility_failure",
                        )
                    if previous_scenario is not None and diagnosis is not None:
                        selection = select_feedback_candidate_batch(
                            candidates,
                            previous_scenario,
                            diagnosis,
                            self.config,
                            self.memory,
                            None,
                            verification,
                            run_seed,
                        )
                    else:
                        selection = select_initial_candidate_batch(
                            candidates,
                            self.config,
                            self.memory,
                            None,
                        )
                    scenario = selection.selected
                    selected_feasibility = evaluate_cut_in_feasibility(
                        scenario
                    )
                    if not selected_feasibility["feasible"]:
                        raise CandidateGenerationError(
                            "Proposed G2V selected scenario failed the shared "
                            "joint kinematic feasibility rule",
                            generation_trace
                            + [
                                {
                                    "candidate_index": "selected",
                                    "status": (
                                        "rejected_selected_joint_kinematic_feasibility"
                                    ),
                                    "scenario": scenario.model_dump(),
                                    "scenario_parameters": (
                                        selected_feasibility[
                                            "scenario_parameters"
                                        ]
                                    ),
                                    "predicted_gap_at_cut_in_m": (
                                        selected_feasibility[
                                            "predicted_gap_at_cut_in_m"
                                        ]
                                    ),
                                    "rejection_reason": (
                                        selected_feasibility[
                                            "rejection_reason"
                                        ]
                                    ),
                                }
                            ],
                            category="joint_kinematic_feasibility_failure",
                        )
                    llm_success = True
                    fallback_used = selection.fallback_used
                    generator_metadata = {
                        "candidate_generation": generation_trace,
                        "candidate_selection": selection.as_dict(),
                    }
                    if feedback_used is not None:
                        feedback_used["candidate_selection"] = selection.as_dict()
                    attempt_detail.update(
                        {
                            "candidate_generation": generation_trace,
                            "candidate_selection": selection.as_dict(),
                            "selected_scenario": scenario.model_dump(),
                            "feedback_used": feedback_used,
                            "generator_metadata": generator_metadata,
                        }
                    )
                    self._persist_attempt_detail(
                        method,
                        iteration,
                        run_seed,
                        attempt_detail,
                    )

                else:

                    raise ValueError(
                        f"Unknown method {method}"
                    )

                if scenario is None:
                    raise RuntimeError("Scenario generator returned no scenario")
                shared_feasibility = evaluate_cut_in_feasibility(
                    scenario
                )
                if not shared_feasibility["feasible"]:
                    raise CandidateGenerationError(
                        "{} selected scenario failed the shared joint "
                        "kinematic feasibility rule".format(method),
                        (
                            getattr(llm_generator, "generation_trace", [])
                            if llm_generator is not None
                            else attempt_detail["candidate_generation"]
                        )
                        + [
                            {
                                "candidate_index": "selected",
                                "status": (
                                    "rejected_selected_joint_kinematic_feasibility"
                                ),
                                "method": method,
                                "attempt_index": iteration,
                                "scenario": scenario.model_dump(),
                                "scenario_parameters": (
                                    shared_feasibility["scenario_parameters"]
                                ),
                                "predicted_gap_at_cut_in_m": (
                                    shared_feasibility[
                                        "predicted_gap_at_cut_in_m"
                                    ]
                                ),
                                "minimum_required_gap_m": (
                                    shared_feasibility[
                                        "minimum_required_gap_m"
                                    ]
                                ),
                                "rejection_reason": (
                                    shared_feasibility["rejection_reason"]
                                ),
                            }
                        ],
                        category="joint_kinematic_feasibility_failure",
                    )
                generation_time_s = time.perf_counter() - generation_started
                generation_deadline = self._generation_deadline_seconds(method)
                if (
                    generation_deadline is not None
                    and generation_time_s > generation_deadline
                ):
                    raise GenerationDeadlineExceeded(
                        "Scenario generation exceeded its {:.1f}s deadline".format(
                            generation_deadline
                        ),
                        getattr(llm_generator, "generation_trace", []),
                    )
                llm_retry_count = llm_generator.last_retry_count if llm_generator is not None else 0
                attempt_detail.update(
                    {
                        "stage": "simulation",
                        "selected_scenario": scenario.model_dump(),
                        "generator_metadata": generator_metadata or {},
                        "generation_time_s": generation_time_s,
                        "llm_retry_count": llm_retry_count,
                    }
                )
                self._persist_attempt_detail(
                    method,
                    iteration,
                    run_seed,
                    attempt_detail,
                )
                stage = "simulation"

                # -------------------------------------------------
                # Measure redundancy AFTER generation
                # -------------------------------------------------
                #
                # This is intentionally performed before CARLA.
                # The candidate is not rejected; redundancy is measured
                # as an experimental outcome.

                assert self.memory is not None
                duplicate = self.memory.is_duplicate(
                    scenario.model_dump()
                )

                # -------------------------------------------------
                # Run CARLA
                # -------------------------------------------------

                raw = self.simulator.run(
                    scenario,
                    run_seed,
                )

                stage = "verification"
                spawn_pair_id = raw.get("spawn_pair_id")
                spawn_pair_pool = raw.get("spawn_pair_pool")
                self._persist_spawn_pair_pool(spawn_pair_pool)
                attempt_detail.update(
                    {
                        "stage": stage,
                        "spawn_pair_id": spawn_pair_id,
                        "spawn_pair_pool": spawn_pair_pool,
                    }
                )
                self._persist_attempt_detail(
                    method,
                    iteration,
                    run_seed,
                    attempt_detail,
                )

                # -------------------------------------------------
                # Safety verification
                # -------------------------------------------------

                result = verify_samples(
                    raw["samples"],
                    raw["collision"],
                    raw["completed"],
                    self.config["safety"],
                    collision_timestamp_s=raw.get("collision_timestamp_s"),
                    collision_timestamp_raw_s=raw.get(
                        "collision_timestamp_raw_s"
                    ),
                    simulation_start_timestamp_s=raw.get(
                        "simulation_start_timestamp_s"
                    ),
                    collision_events=raw.get("collision_events"),
                )

                attempt_status = (
                    "completed" if result.simulation_completed and result.valid
                    else "invalid_scenario" if result.simulation_completed
                    else "simulation_incomplete"
                )
                attempt_detail.update(
                    {
                        "stage": "finished",
                        "status": attempt_status,
                        "verification": result.as_dict(),
                    }
                )
                self._persist_attempt_detail(
                    method,
                    iteration,
                    run_seed,
                    attempt_detail,
                )

                # -------------------------------------------------
                # Store result
                # -------------------------------------------------

                self._record(
                    method,
                    scenario,
                    run_seed,
                    result,
                    raw["wall_clock_time_s"],
                    duplicate,
                    llm_success,
                    iteration,
                    fallback_used,
                    raw["samples"],
                    generation_time_s,
                    llm_retry_count,
                    feedback_used,
                    generator_metadata,
                    attempt_detail,
                    spawn_pair_id,
                    spawn_pair_pool,
                )
                result_recorded = True

                # -------------------------------------------------
                # Update closed-loop state
                # -------------------------------------------------

                if result.simulation_completed and result.valid:
                    previous_scenario = scenario
                    verification = result.as_dict()
                    diagnosis = (
                        diagnose(
                            result,
                            self.config,
                            duplicate,
                            scenario.model_dump(),
                        )
                        if method == "proposed"
                        else None
                    )

                if result.simulation_completed:
                    completed += 1
                    if result.valid:
                        valid_completed += 1
                    else:
                        invalid += 1

                self._record_attempt(
                    method, iteration, run_seed, attempt_status, run_id=f"{self.experiment_id}-{method}-{iteration}",
                    generation_time_s=generation_time_s,
                    llm_retry_count=llm_retry_count,
                    fallback_used=fallback_used,
                    llm_generation_success=llm_success,
                )
                self._record_attempt_event(
                    method, iteration, run_seed, "finished", stage, attempt_status
                )

            except Exception as exc:
                failed += 1
                if stage == "generation":
                    generation_time_s = time.perf_counter() - generation_started
                    llm_retry_count = llm_generator.last_retry_count if llm_generator is not None else 0
                failure_status = "generation_failed" if stage == "generation" else "simulation_failed" if stage == "simulation" else "verification_failed"
                failure_category = str(
                    getattr(
                        exc,
                        "category",
                        "candidate_generation_failure"
                        if isinstance(exc, CandidateGenerationError)
                        else "generation_failure"
                        if stage == "generation"
                        else "carla_execution_failure"
                        if stage == "simulation"
                        else "verification_failure",
                    )
                )
                failure_reason = str(getattr(exc, "reason", str(exc)))
                exception_details = (
                    exc.as_dict()
                    if callable(getattr(exc, "as_dict", None))
                    else getattr(exc, "diagnostics", None)
                )
                spawn_diagnostics = (
                    exception_details.get("diagnostics", exception_details)
                    if isinstance(exception_details, dict)
                    else {}
                )
                if isinstance(spawn_diagnostics, dict):
                    spawn_pair_pool = spawn_diagnostics.get("spawn_pair_pool")
                    if isinstance(spawn_pair_pool, dict):
                        attempt_detail["spawn_pair_pool"] = spawn_pair_pool
                        attempt_detail["spawn_pair_id"] = spawn_diagnostics.get(
                            "spawn_pair_id"
                        )
                        try:
                            self._persist_spawn_pair_pool(spawn_pair_pool)
                        except ValueError as pool_error:
                            attempt_detail["spawn_pool_consistency_error"] = str(
                                pool_error
                            )
                            if isinstance(
                                pool_error,
                                SpawnPairPoolConsistencyError,
                            ):
                                failure_category = pool_error.category
                                failure_reason = str(pool_error)
                if isinstance(exc, CandidateGenerationError):
                    attempt_detail["candidate_generation"] = (
                        _annotate_candidate_trace(method, iteration, exc.trace)
                    )
                    attempt_detail["generation_policy"][
                        "candidate_proposals_used"
                    ] = len(attempt_detail["candidate_generation"])
                attempt_detail.update(
                    {
                        "stage": stage,
                        "status": failure_status,
                        "selected_scenario": (
                            scenario.model_dump()
                            if scenario is not None
                            else None
                        ),
                        "feedback_used": feedback_used,
                        "generator_metadata": generator_metadata or {},
                        "failure": {
                            "stage": stage,
                            "category": failure_category,
                            "reason": failure_reason,
                            "exception_type": type(exc).__name__,
                            "traceback": traceback.format_exc(),
                            "details": exception_details,
                        },
                    }
                )
                self._persist_attempt_detail(
                    method,
                    iteration,
                    run_seed,
                    attempt_detail,
                )
                if scenario is not None and not result_recorded:
                    assert self.memory is not None
                    self.memory.archive_attempt(
                        scenario.model_dump(),
                        method,
                        f"{self.experiment_id}-{method}-{iteration}",
                        failure_status,
                    )
                self._record_attempt(method, iteration, run_seed, failure_status, failure_stage=stage, error=repr(exc),
                                     run_id=f"{self.experiment_id}-{method}-{iteration}",
                                     generation_time_s=generation_time_s, llm_retry_count=llm_retry_count,
                                     fallback_used=fallback_used, llm_generation_success=llm_success,
                                     failure_category=failure_category, failure_reason=failure_reason)
                failure_root = self.root / "failed_attempts"
                failure_root.mkdir(parents=True, exist_ok=True)
                failure_path = failure_root / f"{self.experiment_id}-{method}-{iteration}.json"
                with failure_path.open("w", encoding="utf-8") as failure_handle:
                    json.dump(
                        attempt_detail,
                        failure_handle,
                        indent=2,
                        default=str,
                        allow_nan=False,
                    )
                    failure_handle.flush()
                    os.fsync(failure_handle.fileno())
                self._record_attempt_event(
                    method, iteration, run_seed, "finished", stage, failure_status
                )
                LOGGER.exception(
                    "Run %s failed during %s; no successful result was recorded",
                    iteration, stage,
                )
                if isinstance(exc, SpawnPairPoolConsistencyError):
                    raise

        # ---------------------------------------------------------
        # Experiment summary log
        # ---------------------------------------------------------

        log_path = Path(
            "results/experiment_log.md"
        )

        with log_path.open(
            "a",
            encoding="utf-8",
        ) as handle:
            handle.write(
                f"\n- experiment_id: {self.experiment_id}; "
                f"method: {method}; "
                f"requested: {runs}; "
                f"completed: {completed}; "
                f"invalid: {invalid}; "
                f"failed: {failed}; "
                f"CARLA: configured runtime; "
                f"LLM: {self.config['ollama']['model']}; "
                f"seed: {self.seed}\n"
            )

        runtime_path = self.root / f"method_runtime_{method}.json"
        prior_runtime = 0.0
        if runtime_path.exists():
            prior_runtime = float(json.loads(runtime_path.read_text(encoding="utf-8")).get("runtime_s", 0.0))
        runtime_path.write_text(
            json.dumps(
                {
                    "experiment_id": self.experiment_id,
                    "master_seed": self.seed,
                    "method": method,
                    "runtime_s": prior_runtime + time.perf_counter() - method_started,
                    "max_attempts": runs,
                    "target_completed": target_completed,
                    "completed_simulations": completed,
                    "valid_completed_simulations": valid_completed,
                    "invalid_completed_simulations": invalid,
                },
                indent=2,
                allow_nan=False,
            ),
            encoding="utf-8",
        )