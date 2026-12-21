"""Run the six-method closed-loop scenario comparison."""

from __future__ import annotations

import csv
import json
import logging
import os
import random
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from src.carla_sim.simulator import CarlaSimulator
from src.config_loader import (
    load_config,
    make_experiment_id,
    prepare_experiment,
    validate_experiment_seed,
)
from src.feedback.diagnosis import SafetyDiagnosis, diagnose
from src.feedback.memory import ScenarioMemory
from src.llm.client import OllamaClient
from src.scenario.llm_generator import LLMGenerator
from src.scenario.mutation import mutation_guidance, mutate_scenario
from src.scenario.feedback_generator import (
    choose_feedback_candidate,
    select_feedback_candidate,
)
from src.scenario.random_generator import RandomGenerator
from src.scenario.scenic_dsl_generator import ScenicDslGenerator
from src.scenario.chatscene_generator import ChatSceneInspiredGenerator
from src.scenario.schema import CutInScenario
from src.verification.safety_verifier import SafetyResult, verify_samples


LOGGER = logging.getLogger(__name__)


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
            self.root = existing_root
        else:
            if existing_root.exists():
                raise FileExistsError(f"Experiment already exists; use --resume: {existing_root}")
            self.root = prepare_experiment(config, self.experiment_id, config_source)
            metadata_path = self.root / "metadata.json"
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
            metadata["master_seed"] = self.seed
            metadata["experiment_role"] = self.experiment_role
            metadata_path.write_text(json.dumps(metadata, indent=2, allow_nan=False), encoding="utf-8")

        self.results_path = self.root / "results.csv"

        # Memory is initialized per method inside run(); methods must not
        # see each other's scenario histories in a controlled comparison.
        self.memory: Optional[ScenarioMemory] = None
        self.attempts_path = self.root / "attempts.csv"
        self.attempt_events_path = self.root / "attempt_events.jsonl"

        self.simulator = CarlaSimulator(config)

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
                "parameters": parameters,
                **result.as_dict(),
            }
        )

    def _record_attempt(
        self, method: str, iteration: int, run_seed: int, status: str,
        failure_stage: str = "", error: str = "", run_id: str = "",
        generation_time_s: float = float("nan"), llm_retry_count: int = 0,
        fallback_used: bool = False, llm_generation_success: bool = False,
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
        }
        new_file = not self.attempts_path.exists()
        with self.attempts_path.open("a", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(row))
            if new_file:
                writer.writeheader()
            writer.writerow(row)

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
            )
            self._record_attempt_event(
                method, int(event["iteration"]), int(event["run_seed"]),
                "finished", event.get("stage", ""), status,
            )

    def _restore_state(self, method: str) -> Any:
        if not self.results_path.exists():
            return None, None, None
        with self.results_path.open(newline="", encoding="utf-8") as handle:
            rows = [row for row in csv.DictReader(handle) if row["method"] == method]
        if not rows:
            return None, None, None
        payload_path = self.root / f"{rows[-1]['run_id']}.json"
        payload = json.loads(payload_path.read_text(encoding="utf-8"))
        scenario = CutInScenario(**payload["scenario"])
        result = SafetyResult(**payload["verification"])
        duplicate = rows[-1].get("duplicate_flag", "False").lower() == "true"
        return scenario, result.as_dict(), diagnose(
            result, self.config, duplicate, scenario.model_dump()
        )

    def run(
        self,
        method: str,
        runs: int,
        target_completed: Optional[int] = None,
    ) -> None:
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
                if method == "random" or (method == "search_only" and previous_scenario is None):
                    random_generator.generate()
                continue

            llm_success = False
            fallback_used = False
            feedback_used: Optional[Dict[str, Any]] = None
            generation_started = time.perf_counter()
            generation_time_s = float("nan")
            llm_retry_count = 0
            generator_metadata: Optional[Dict[str, Any]] = None
            stage = "generation"
            self._record_attempt_event(method, iteration, run_seed, "started", stage)

            try:
                # -------------------------------------------------
                # Generate scenario
                # -------------------------------------------------

                if method == "random":

                    scenario = random_generator.generate()

                elif method == "llm_only":

                    if llm_generator is None:
                        raise RuntimeError(
                            "LLM generator was not initialized."
                        )

                    # Independent LLM baseline.
                    scenario = llm_generator.generate()

                    llm_success = True

                elif method == "search_only":
                    # Search-based baseline: no LLM. Start with a random
                    # valid scenario, then apply bounded diagnosis-driven
                    # mutations using the same measured safety feedback.
                    if previous_scenario is None or diagnosis is None:
                        scenario = random_generator.generate()
                    else:
                        scenario = mutate_scenario(previous_scenario, diagnosis, self.config)

                elif method == "scenic_dsl":
                    if llm_generator is None:
                        raise RuntimeError("LLM generator was not initialized.")
                    scenario, generator_metadata = ScenicDslGenerator(
                        self.config, run_seed
                    ).from_candidate(llm_generator.generate())
                    llm_success = True

                elif method == "chatscene":
                    scenario, generator_metadata = ChatSceneInspiredGenerator(
                        self.config, run_seed
                    ).generate()

                elif method == "proposed":

                    if llm_generator is None:
                        raise RuntimeError(
                            "LLM generator was not initialized."
                        )

                    # -------------------------------------------------
                    # First iteration
                    # -------------------------------------------------
                    if (
                        previous_scenario is None
                        or diagnosis is None
                    ):
                        # No previous verification exists yet.
                        # Therefore LLM generates the initial scenario.
                        scenario = llm_generator.generate(
                            history=self.memory.records[
                                -self.config["experiment"][
                                    "recent_history_size"
                                ]:
                            ]
                        )

                        llm_success = True

                    # -------------------------------------------------
                    # Closed-loop iterations
                    # -------------------------------------------------
                    else:
                        # CARLA result from previous iteration
                        # has already been converted into a deterministic
                        # safety diagnosis.
                        #
                        # Convert that diagnosis into structured
                        # mutation guidance for the LLM.

                        guidance = mutation_guidance(
                            diagnosis,
                            self.config,
                        )

                        diagnosis_payload = diagnosis.as_dict()

                        diagnosis_payload[
                            "mutation_guidance"
                        ] = guidance.as_dict()
                        feedback_used = {
                            "previous_scenario": previous_scenario.model_dump(),
                            "verification": verification,
                            "diagnosis": diagnosis_payload,
                        }

                        # Ask the LLM to generate the NEXT scenario.
                        #
                        # The LLM receives:
                        #   1. previous scenario
                        #   2. actual CARLA verification
                        #   3. deterministic diagnosis
                        #   4. mutation guidance
                        #   5. recent scenario history

                        scenario = llm_generator.generate(
                            previous=previous_scenario.model_dump(),
                            verification=verification,
                            diagnosis=diagnosis_payload,
                            history=self.memory.records[
                                -self.config["experiment"][
                                    "recent_history_size"
                                ]:
                            ],
                        )

                        llm_success = True
                        selection = select_feedback_candidate(
                            scenario,
                            previous_scenario,
                            diagnosis,
                            self.config,
                            self.memory,
                            self.config["experiment"]["recent_history_size"],
                            verification,
                        )
                        scenario = selection.selected
                        fallback_used = selection.fallback_used
                        feedback_used["candidate_selection"] = selection.as_dict()

                else:

                    raise ValueError(
                        f"Unknown method {method}"
                    )

                generation_time_s = time.perf_counter() - generation_started
                per_attempt_timeout = float(
                    self.config.get("improved_proposed", {}).get(
                        "per_attempt_generation_timeout_s",
                        0.0,
                    )
                )
                if per_attempt_timeout > 0.0 and generation_time_s > per_attempt_timeout:
                    if llm_generator is not None:
                        llm_generator.client.cancel()
                    raise TimeoutError(
                        "Candidate generation exceeded {:.1f}s".format(per_attempt_timeout)
                    )
                llm_retry_count = llm_generator.last_retry_count if llm_generator is not None else 0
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
                    scenario.model_dump(),
                    self.config["experiment"][
                        "recent_history_size"
                    ],
                )

                # -------------------------------------------------
                # Run CARLA
                # -------------------------------------------------

                raw = self.simulator.run(
                    scenario,
                    run_seed,
                )

                stage = "verification"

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
                )

                # -------------------------------------------------
                # Update closed-loop state
                # -------------------------------------------------

                previous_scenario = scenario

                verification = result.as_dict()

                # The diagnosis is generated ONLY from measured
                # verification data and the duplicate flag.
                diagnosis = diagnose(
                    result,
                    self.config,
                    duplicate,
                    scenario.model_dump(),
                )

                if result.simulation_completed:
                    completed += 1
                    if result.valid:
                        valid_completed += 1
                    else:
                        invalid += 1

                attempt_status = (
                    "completed" if result.simulation_completed and result.valid
                    else "invalid_scenario" if result.simulation_completed
                    else "simulation_incomplete"
                )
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
                self._record_attempt(method, iteration, run_seed, failure_status, failure_stage=stage, error=repr(exc),
                                     run_id=f"{self.experiment_id}-{method}-{iteration}",
                                     generation_time_s=generation_time_s, llm_retry_count=llm_retry_count,
                                     fallback_used=fallback_used, llm_generation_success=llm_success)
                if feedback_used is not None:
                    failure_root = self.root / "failed_attempts"
                    failure_root.mkdir(parents=True, exist_ok=True)
                    (failure_root / "{}.json".format(
                        f"{self.experiment_id}-{method}-{iteration}"
                    )).write_text(
                        json.dumps(
                            {
                                "experiment_id": self.experiment_id,
                                "method": method,
                                "iteration": iteration,
                                "run_seed": run_seed,
                                "failure_stage": stage,
                                "error": repr(exc),
                                "feedback_used": feedback_used,
                            },
                            indent=2,
                            default=str,
                            allow_nan=False,
                        ),
                        encoding="utf-8",
                    )
                self._record_attempt_event(
                    method, iteration, run_seed, "finished", stage, failure_status
                )
                LOGGER.exception(
                    "Run %s failed during %s; no successful result was recorded",
                    iteration, stage,
                )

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