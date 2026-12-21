"""Run comparable random, LLM-only, and proposed experiments."""

from __future__ import annotations

import csv
import json
import logging
import random
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from src.carla_sim.simulator import CarlaSimulator
from src.config_loader import make_experiment_id, prepare_experiment
from src.feedback.diagnosis import SafetyDiagnosis, diagnose
from src.feedback.memory import ScenarioMemory
from src.llm.client import OllamaClient
from src.scenario.llm_generator import LLMGenerator
from src.scenario.mutation import mutation_guidance, mutate_scenario
from src.scenario.feedback_generator import choose_feedback_candidate
from src.scenario.random_generator import RandomGenerator
from src.verification.safety_verifier import SafetyResult, verify_samples


LOGGER = logging.getLogger(__name__)


class ExperimentRunner:
    def __init__(
        self,
        config: Dict[str, Any],
        experiment_id: Optional[str] = None,
        seed: Optional[int] = None,
    ) -> None:
        self.config = config

        self.seed = (
            seed
            if seed is not None
            else config["experiment"]["random_seed"]
        )

        self.experiment_id = experiment_id or make_experiment_id()

        self.root = prepare_experiment(
            config,
            self.experiment_id,
        )

        self.results_path = self.root / "results.csv"

        # Memory is initialized per method inside run(); methods must not
        # see each other's scenario histories in a controlled comparison.
        self.memory: Optional[ScenarioMemory] = None
        self.attempts_path = self.root / "attempts.csv"

        self.simulator = CarlaSimulator(config)

        self.fields = [
            "timestamp",
            "run_id",
            "method",
            "scenario_id",
            "seed",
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
            "min_ttc_s",
            "min_distance_m",
            "max_lane_deviation_m",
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
        }

        new_file = not self.results_path.exists()

        with self.results_path.open(
            "a",
            newline="",
            encoding="utf-8",
        ) as handle:
            writer = csv.DictWriter(
                handle,
                fieldnames=self.fields,
                extrasaction="ignore",
            )

            if new_file:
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
                },
                indent=2,
                default=str,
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
    ) -> None:
        row = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "experiment_id": self.experiment_id, "method": method,
            "iteration": iteration, "seed": run_seed, "status": status,
            "failure_stage": failure_stage, "error": error[:1000], "run_id": run_id,
        }
        new_file = not self.attempts_path.exists()
        with self.attempts_path.open("a", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(row))
            if new_file:
                writer.writeheader()
            writer.writerow(row)

    def run(
        self,
        method: str,
        runs: int,
    ) -> None:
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
        if method in {"llm_only", "proposed", "fgbm"}:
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

        previous_scenario: Optional[Any] = None
        verification: Optional[Dict[str, Any]] = None
        diagnosis: Optional[SafetyDiagnosis] = None

        completed = 0
        invalid = 0
        failed = 0

        # ---------------------------------------------------------
        # Experiment loop
        # ---------------------------------------------------------
        for iteration in range(runs):
            run_seed = rng.randrange(2**31)

            llm_success = False
            fallback_used = False
            stage = "generation"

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

                elif method == "fgbm":
                    if llm_generator is None:
                        raise RuntimeError("LLM generator was not initialized.")

                    if previous_scenario is None or diagnosis is None:
                        scenario = llm_generator.generate(
                            history=self.memory.records[
                                -self.config["experiment"]["recent_history_size"]:
                            ]
                        )
                        llm_success = True
                    else:
                        guidance = mutation_guidance(diagnosis, self.config)
                        diagnosis_payload = diagnosis.as_dict()
                        diagnosis_payload["mutation_guidance"] = guidance.as_dict()
                        candidate = None
                        try:
                            candidate = llm_generator.generate(
                                previous=previous_scenario.model_dump(),
                                verification=verification,
                                diagnosis=diagnosis_payload,
                                history=self.memory.records[
                                    -self.config["experiment"]["recent_history_size"]:
                                ],
                            )
                            llm_success = True
                        except Exception:
                            # Keep the run budget useful when the LLM repeatedly
                            # emits malformed/out-of-range output: use a bounded
                            # mutation of the last valid scenario and record it.
                            LOGGER.exception("LLM candidate generation failed; attempting bounded mutation fallback")

                        assert self.memory is not None
                        candidate_duplicate = (
                            self.memory.is_duplicate(
                                candidate.model_dump(),
                                self.config["experiment"]["recent_history_size"],
                            ) if candidate is not None else True
                        )
                        scenario, fallback_used = choose_feedback_candidate(
                            candidate, previous_scenario, diagnosis, self.config, candidate_duplicate
                        )

                else:

                    raise ValueError(
                        f"Unknown method {method}"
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
                )

                completed += 1

                if not result.valid:
                    invalid += 1

                self._record_attempt(
                    method, iteration, run_seed, "completed", run_id=f"{self.experiment_id}-{method}-{iteration}"
                )

            except Exception as exc:
                failed += 1
                failure_status = "generation_failed" if stage == "generation" else "simulation_failed" if stage == "simulation" else "verification_failed"
                self._record_attempt(method, iteration, run_seed, failure_status, failure_stage=stage, error=repr(exc))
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