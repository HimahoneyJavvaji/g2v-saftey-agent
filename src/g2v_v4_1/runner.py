"""Append-only G2V-V4.1 experiment orchestration and simulator handoff."""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import sys
import copy
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple
from uuid import uuid4

import yaml

from src.scenario.schema import CutInScenario
from src.verification.safety_verifier import verify_samples

from .adaptation import accepted_mutations, bounded_mutations
from .config import validate_config
from .execution import CandidateRejectedForExecution, execute_candidate
from .feedback import build_feedback
from .generation import (
    G2Vv41GenerationError,
    G2Vv41Generator,
    generation_counts,
)
from .selection import G2Vv41Selection, select_candidate
from .trace import GenerationTraceRecorder
from .validation import validate_candidate


WORKSPACE = Path(__file__).resolve().parents[2]
DEFAULT_OUTPUT_ROOT = WORKSPACE / "results" / "g2v_v4_1"

SAFETY_MEASUREMENT_FIELDS = (
    "collision",
    "collision_timestamp_s",
    "collision_timestamp_raw_s",
    "collision_callback_count",
    "min_ttc_s",
    "min_ttc_timestamp_s",
    "ttc_status",
    "ttc_reason",
    "min_cut_in_ttc_s",
    "min_cut_in_ttc_timestamp_s",
    "cut_in_ttc_status",
    "cut_in_ttc_reason",
    "min_distance_m",
    "max_closing_speed_mps",
    "estimated_reaction_distance_m",
    "min_bounding_box_clearance_m",
    "bounding_box_clearance_status",
    "risk_level",
    "primary_issue",
)


def _json_safe(value: Any) -> Any:
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, Path):
        return str(value)
    if hasattr(value, "as_dict"):
        return _json_safe(value.as_dict())
    if hasattr(value, "model_dump"):
        return _json_safe(value.model_dump())
    if isinstance(value, dict):
        return {str(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    return value


def _write_json_exclusive(path: Path, payload: Dict[str, Any]) -> None:
    with path.open("x", encoding="utf-8") as handle:
        json.dump(
            _json_safe(payload),
            handle,
            sort_keys=True,
            indent=2,
            ensure_ascii=False,
            allow_nan=False,
        )
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())


def _write_summary_exclusive(
    experiment_root: Path,
    payload: Dict[str, Any],
) -> Path:
    summary_path = experiment_root / "summary.json"
    continuation_index = 1
    while summary_path.exists():
        summary_path = experiment_root / (
            "summary_continuation_{:03d}.json".format(continuation_index)
        )
        continuation_index += 1
    _write_json_exclusive(summary_path, payload)
    return summary_path


class _AppendOnlyEventLog:
    def __init__(self, path: Path, append: bool = False):
        self.path = path
        self.handle = path.open("a" if append else "x", encoding="utf-8")

    def append(self, event: Dict[str, Any]) -> None:
        self.handle.write(
            json.dumps(
                _json_safe(event),
                sort_keys=True,
                ensure_ascii=False,
                allow_nan=False,
            )
        )
        self.handle.write("\n")
        self.handle.flush()
        os.fsync(self.handle.fileno())

    def close(self) -> None:
        if not self.handle.closed:
            self.handle.close()


class NoFeasibleSelectionError(RuntimeError):
    """No novel feasible LLM or bounded fallback candidate was available."""

    def __init__(self, message: str, mutations: Optional[List[Dict[str, Any]]] = None):
        RuntimeError.__init__(self, message)
        self.mutations = mutations or []


def _new_experiment_id() -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return "g2v_v4_1_{}_{}".format(stamp, uuid4().hex[:12])


def _snapshot_bytes(config: Dict[str, Any], supplied: Optional[bytes]) -> bytes:
    if supplied is not None:
        return supplied
    return yaml.safe_dump(
        config,
        sort_keys=True,
        allow_unicode=True,
    ).encode("utf-8")


def _attempt_seed(master_seed: int, attempt_index: int) -> int:
    return int(master_seed) * 100 + int(attempt_index)


def _measurement_snapshot(verification: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    if not isinstance(verification, dict):
        return None
    return {
        key: verification.get(key)
        for key in SAFETY_MEASUREMENT_FIELDS
    }


def _feedback_after_execution_failure(
    scenario: CutInScenario,
    safety: Dict[str, Any],
    reason: str,
    raw: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    result = raw if isinstance(raw, dict) else {}
    verification = {
        "valid": False,
        "simulation_completed": result.get("completed", False),
        "collision": result.get("collision"),
        "collision_timestamp_s": result.get("collision_timestamp_s"),
        "collision_timestamp_raw_s": result.get("collision_timestamp_raw_s"),
        "collision_events": result.get("collision_events"),
        "min_ttc_s": None,
        "min_distance_m": None,
        "max_closing_speed_mps": None,
        "failure_reason": reason,
    }
    return build_feedback(
        verification,
        scenario.model_dump(),
        safety,
        failure_reason=reason,
    ).as_dict()


def _selection_with_fallback(
    candidates: Sequence[CutInScenario],
    trace: Sequence[Dict[str, Any]],
    config: Dict[str, Any],
    history: Sequence[Dict[str, Any]],
    previous: Optional[CutInScenario],
    feedback: Optional[Dict[str, Any]],
    seed: int,
) -> Tuple[G2Vv41Selection, List[Dict[str, Any]]]:
    previous_data = previous.model_dump() if previous is not None else None
    try:
        return (
            select_candidate(
                candidates,
                trace,
                config,
                history,
                previous=previous_data,
                feedback=feedback,
            ),
            [],
        )
    except ValueError as error:
        if (
            str(error) != "No novel feasible V4.1 candidate is available"
            or previous is None
            or feedback is None
        ):
            raise

    mutations = bounded_mutations(
        previous,
        feedback,
        config,
        int(config["g2v_v4_1"]["fallback_adaptation_limit"]),
        seed,
    )
    fallback_candidates = accepted_mutations(mutations)
    if not fallback_candidates:
        raise NoFeasibleSelectionError(
            "No novel feasible V4.1 candidate or bounded fallback was available",
            mutations,
        )
    fallback_trace = [
        {
            "candidate_index": row["candidate_index"],
            "status": "accepted_feasible",
            "scenario": row["candidate"].model_dump(),
            "generation_reliability": 1.0,
        }
        for row in mutations
        if row.get("status") == "accepted_feasible"
        and isinstance(row.get("candidate"), CutInScenario)
    ]
    try:
        selection = select_candidate(
            fallback_candidates,
            fallback_trace,
            config,
            history,
            previous=previous_data,
            feedback=feedback,
            source="fallback_mutation",
        )
    except ValueError as error:
        raise NoFeasibleSelectionError(str(error), mutations)
    return selection, mutations


def _fallback_trace_for_log(rows: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    result = []
    for row in rows:
        item = {key: value for key, value in row.items() if key != "candidate"}
        candidate = row.get("candidate")
        item["candidate"] = (
            candidate.model_dump()
            if isinstance(candidate, CutInScenario)
            else None
        )
        result.append(item)
    return result


class G2Vv41ExperimentRunner:
    """Run bounded attempts with append-only logs and guarded continuation."""

    def __init__(
        self,
        config: Dict[str, Any],
        simulator: Any,
        llm_client: Any,
        output_root: Optional[Path] = None,
        config_snapshot: Optional[bytes] = None,
        experiment_id: Optional[str] = None,
        resume: bool = False,
    ):
        self.config = validate_config(copy.deepcopy(config))
        self.simulator = simulator
        self.generator = G2Vv41Generator(llm_client, self.config)
        self.output_root = Path(output_root or DEFAULT_OUTPUT_ROOT)
        self.config_snapshot = _snapshot_bytes(self.config, config_snapshot)
        try:
            snapshot_config = yaml.safe_load(
                self.config_snapshot.decode("utf-8")
            )
        except (AttributeError, UnicodeDecodeError, yaml.YAMLError) as error:
            raise ValueError("configuration snapshot is not valid UTF-8 YAML") from error
        if snapshot_config != self.config:
            raise ValueError(
                "configuration snapshot does not match the validated runner config"
            )
        self.experiment_id = experiment_id or _new_experiment_id()
        if (
            not isinstance(self.experiment_id, str)
            or re.match(r"^[A-Za-z0-9][A-Za-z0-9_-]*$", self.experiment_id) is None
        ):
            raise ValueError("experiment_id contains unsupported path characters")
        self.resume = bool(resume)
        self._has_run = False

    def _prepare_resume(
        self,
        experiment_root: Path,
        master_seed: int,
        attempts: int,
        target_completed: Optional[int],
        config_hash: str,
    ) -> Dict[str, Any]:
        if not experiment_root.is_dir():
            raise FileNotFoundError(
                "Cannot continue missing experiment: {}".format(experiment_root)
            )
        metadata_path = experiment_root / "metadata.json"
        config_path = experiment_root / "config.yaml"
        attempts_path = experiment_root / "attempts.jsonl"
        trace_directory = experiment_root / "generation_traces"
        if not all(path.is_file() for path in (metadata_path, config_path, attempts_path)):
            raise ValueError("Existing experiment is missing required durable files")
        if not trace_directory.is_dir():
            raise ValueError("Existing experiment is missing generation traces")

        metadata_bytes = metadata_path.read_bytes()
        metadata = json.loads(metadata_bytes.decode("utf-8"))
        if metadata.get("experiment_id") != self.experiment_id:
            raise ValueError("Existing experiment ID does not match")
        if metadata.get("master_seed") != master_seed:
            raise ValueError("Existing experiment master seed does not match")
        if metadata.get("attempts_requested") != attempts:
            raise ValueError("Existing experiment attempt budget does not match")
        if metadata.get("target_valid_completed_simulations") != target_completed:
            raise ValueError("Existing experiment completion target does not match")
        if metadata.get("configuration_sha256") != config_hash:
            raise ValueError("Existing experiment configuration hash does not match")
        if config_path.read_bytes() != self.config_snapshot:
            raise ValueError("Existing experiment configuration snapshot differs")
        if hashlib.sha256(config_path.read_bytes()).hexdigest() != config_hash:
            raise ValueError("Existing experiment configuration snapshot hash is invalid")

        existing_events = []
        with attempts_path.open(encoding="utf-8") as handle:
            for line_number, line in enumerate(handle, start=1):
                if not line.strip():
                    raise ValueError(
                        "Existing attempt log has an empty line at {}".format(
                            line_number
                        )
                    )
                event = json.loads(line)
                if not isinstance(event, dict):
                    raise ValueError(
                        "Existing attempt log row {} is not an object".format(
                            line_number
                        )
                    )
                if (
                    event.get("experiment_id") != self.experiment_id
                    or event.get("master_seed") != master_seed
                    or event.get("configuration_sha256") != config_hash
                ):
                    raise ValueError(
                        "Existing attempt log contains a mismatched experiment row"
                    )
                existing_events.append(event)

        started_by_index = {}
        results_by_index = {}
        for event in existing_events:
            attempt_index = event.get("attempt_index")
            if attempt_index is None:
                continue
            if (
                isinstance(attempt_index, bool)
                or not isinstance(attempt_index, int)
                or attempt_index < 0
                or attempt_index >= attempts
            ):
                raise ValueError("Existing attempt log has an invalid attempt index")
            if event.get("event") == "attempt":
                if attempt_index in started_by_index:
                    raise ValueError("Existing attempt log has duplicate attempt starts")
                started_by_index[attempt_index] = event
            elif event.get("event") == "attempt_result":
                if attempt_index in results_by_index:
                    raise ValueError("Existing attempt log has duplicate attempt results")
                results_by_index[attempt_index] = event
        if any(index not in started_by_index for index in results_by_index):
            raise ValueError("Existing attempt result has no durable attempt start")
        if sorted(started_by_index) != list(range(len(started_by_index))):
            raise ValueError("Existing attempt indices are not contiguous")
        orphaned_indices = sorted(
            set(started_by_index) - set(results_by_index)
        )
        if len(orphaned_indices) > 1 or (
            orphaned_indices
            and orphaned_indices[0] != max(started_by_index)
        ):
            raise ValueError("Only a single final orphaned attempt can be continued")

        legacy_metadata = metadata.get("resume_supported") is not True
        original_metadata_hash = hashlib.sha256(metadata_bytes).hexdigest()
        prior_continuations = sorted(
            experiment_root.glob("continuation_*.json")
        )
        for path in prior_continuations:
            previous_continuation = json.loads(
                path.read_text(encoding="utf-8")
            )
            if (
                previous_continuation.get("experiment_id") != self.experiment_id
                or previous_continuation.get("configuration_sha256") != config_hash
                or previous_continuation.get("original_metadata_sha256")
                != original_metadata_hash
                or previous_continuation.get("append_only") is not True
            ):
                raise ValueError(
                    "Existing continuation manifest does not match this experiment"
                )
        if legacy_metadata and not (
            (
                orphaned_indices
                and not (experiment_root / "summary.json").exists()
            )
            or prior_continuations
        ):
            raise ValueError(
                "Legacy experiment metadata does not support continuation unless "
                "the final attempt has a durable start-only interruption"
            )

        continuation_index = 1
        continuation_path = experiment_root / "continuation_{:03d}.json".format(
            continuation_index
        )
        while continuation_path.exists():
            continuation_index += 1
            continuation_path = experiment_root / "continuation_{:03d}.json".format(
                continuation_index
            )
        prior_attempt_log_hash = hashlib.sha256(
            attempts_path.read_bytes()
        ).hexdigest()
        continuation_manifest = {
            "experiment_id": self.experiment_id,
            "continuation_index": continuation_index,
            "created_at_utc": datetime.now(timezone.utc).isoformat(),
            "master_seed": master_seed,
            "attempts_requested": attempts,
            "target_valid_completed_simulations": target_completed,
            "configuration_sha256": config_hash,
            "original_metadata_sha256": original_metadata_hash,
            "prior_attempt_log_sha256": prior_attempt_log_hash,
            "orphaned_attempt_indices": orphaned_indices,
            "legacy_resume_metadata": legacy_metadata,
            "append_only": True,
        }
        _write_json_exclusive(continuation_path, continuation_manifest)

        event_log = _AppendOnlyEventLog(attempts_path, append=True)
        terminal_results = list(results_by_index.values())
        try:
            for attempt_index in orphaned_indices:
                started = started_by_index[attempt_index]
                trace_relative = Path(started["generation_trace_path"])
                trace_path = experiment_root / trace_relative
                trace_rows = []
                if trace_path.is_file():
                    with trace_path.open(encoding="utf-8") as trace_handle:
                        trace_rows = [
                            json.loads(line)
                            for line in trace_handle
                            if line.strip()
                        ]
                accepted_candidate_ids = [
                    row["scenario"]["scenario_id"]
                    for row in trace_rows
                    if row.get("status") == "accepted_feasible"
                    and isinstance(row.get("scenario"), dict)
                    and row["scenario"].get("scenario_id")
                ]
                common = self._base_event(
                    "attempt",
                    master_seed,
                    started.get("run_seed"),
                    attempt_index,
                    config_hash,
                )
                interrupted = dict(
                    common,
                    event="attempt_result",
                    status="interrupted",
                    failure_category="prior_process_termination",
                    failure_reason=(
                        "The prior process exited after the durable attempt start "
                        "without a terminal record; no completion or measurement "
                        "is inferred."
                    ),
                    accepted_candidate_ids=accepted_candidate_ids,
                    generation_counts=generation_counts(trace_rows),
                    feedback_used_for_generation=started.get(
                        "feedback_used_for_generation"
                    ),
                    generation_trace_path=str(trace_relative),
                    simulation_started=None,
                    simulation_completed=None,
                    verification_valid=None,
                    safety_measurements=None,
                    maneuver_status=None,
                    selected_candidate=None,
                )
                event_log.append(interrupted)
                terminal_results.append(interrupted)

            next_attempt_index = max(started_by_index) + 1 if started_by_index else 0
            event_log.append(dict(
                self._base_event(
                    "continuation_started",
                    master_seed,
                    None,
                    None,
                    config_hash,
                ),
                continuation_index=continuation_index,
                next_attempt_index=next_attempt_index,
                orphaned_attempt_indices=orphaned_indices,
            ))
        except Exception:
            event_log.close()
            raise

        terminal_results.sort(key=lambda row: row["attempt_index"])
        history = []
        previous = None
        feedback = None
        history_statuses = {
            "simulation_failed",
            "verification_failed",
            "simulation_incomplete",
            "simulation_completed_maneuver_incomplete",
            "simulation_completed_maneuver_unknown",
            "completed",
            "invalid_completed",
        }
        for result in terminal_results:
            scenario_data = result.get("selected_candidate")
            if (
                result.get("status") in history_statuses
                and isinstance(scenario_data, dict)
            ):
                previous = CutInScenario(**scenario_data)
                feedback = result.get("feedback_for_next_generation")
                history.append({
                    "parameters": scenario_data,
                    "verification": result.get("verification"),
                    "structured_feedback": result.get("structured_feedback"),
                    "attempt_status": result.get("status"),
                })

        return {
            "event_log": event_log,
            "next_attempt_index": next_attempt_index,
            "final_attempts": terminal_results,
            "history": history,
            "previous": previous,
            "feedback": feedback,
            "config_hash": config_hash,
        }

    def _base_event(
        self,
        event_type: str,
        master_seed: int,
        run_seed: Optional[int],
        attempt_index: Optional[int],
        config_hash: str,
    ) -> Dict[str, Any]:
        return {
            "event": event_type,
            "experiment_id": self.experiment_id,
            "master_seed": int(master_seed),
            "run_seed": run_seed,
            "attempt_index": attempt_index,
            "configuration_sha256": config_hash,
            "config_version": self.config["version"],
        }

    def run(
        self,
        master_seed: int,
        attempts: int,
        target_completed: Optional[int] = None,
    ) -> Path:
        if self._has_run:
            raise RuntimeError("Runner instances are single-use; create a new experiment")
        if isinstance(master_seed, bool) or not isinstance(master_seed, int):
            raise ValueError("master_seed must be an integer")
        if isinstance(attempts, bool) or not isinstance(attempts, int) or attempts < 1:
            raise ValueError("attempts must be a positive integer")
        if target_completed is not None:
            if (
                isinstance(target_completed, bool)
                or not isinstance(target_completed, int)
                or target_completed < 1
                or target_completed > attempts
            ):
                raise ValueError(
                    "target_completed must be between 1 and attempts"
                )
        self._has_run = True

        self.output_root.mkdir(parents=True, exist_ok=True)
        experiment_root = self.output_root / self.experiment_id
        config_hash = hashlib.sha256(self.config_snapshot).hexdigest()
        if self.resume:
            resume_state = self._prepare_resume(
                experiment_root,
                master_seed,
                attempts,
                target_completed,
                config_hash,
            )
            event_log = resume_state["event_log"]
            final_attempts = resume_state["final_attempts"]
            history = resume_state["history"]
            previous = resume_state["previous"]
            feedback = resume_state["feedback"]
            start_attempt_index = resume_state["next_attempt_index"]
        else:
            experiment_root.mkdir(exist_ok=False)
            config_path = experiment_root / "config.yaml"
            with config_path.open("xb") as handle:
                handle.write(self.config_snapshot)
                handle.flush()
                os.fsync(handle.fileno())
            metadata = {
                "experiment_id": self.experiment_id,
                "master_seed": int(master_seed),
                "attempts_requested": int(attempts),
                "target_valid_completed_simulations": (
                    int(target_completed) if target_completed is not None else None
                ),
                "created_at_utc": datetime.now(timezone.utc).isoformat(),
                "python_version": sys.version,
                "config_version": self.config["version"],
                "configuration_snapshot": "config.yaml",
                "configuration_sha256": config_hash,
                "generation_trace_directory": "generation_traces",
                "attempt_log": "attempts.jsonl",
                "resume_supported": True,
            }
            _write_json_exclusive(experiment_root / "metadata.json", metadata)
            (experiment_root / "generation_traces").mkdir(exist_ok=False)
            event_log = _AppendOnlyEventLog(
                experiment_root / "attempts.jsonl"
            )
            final_attempts = []
            history = []
            previous = None
            feedback = None
            start_attempt_index = 0
        active_attempt_index: Optional[int] = None

        try:
            for attempt_index in range(start_attempt_index, attempts):
                if target_completed is not None and sum(
                    row.get("verification_valid") is True
                    and row.get("simulation_completed") is True
                    for row in final_attempts
                ) >= target_completed:
                    break
                active_attempt_index = attempt_index
                run_seed = _attempt_seed(master_seed, attempt_index)
                feedback_used = dict(feedback) if feedback is not None else None
                trace_relative = Path("generation_traces") / (
                    "attempt-{:04d}-seed-{}.jsonl".format(attempt_index, run_seed)
                )
                trace_recorder = GenerationTraceRecorder(
                    experiment_root / trace_relative
                )
                common = self._base_event(
                    "attempt",
                    master_seed,
                    run_seed,
                    attempt_index,
                    config_hash,
                )
                event_log.append(dict(
                    common,
                    status="started",
                    feedback_used_for_generation=feedback_used,
                    history_records_available=len(history),
                    generation_trace_path=str(trace_relative),
                ))

                try:
                    candidates, generation_trace = self.generator.generate_candidates(
                        master_seed=run_seed,
                        limit=int(self.config["g2v_v4_1"]["candidate_limit"]),
                        feedback=feedback_used,
                        previous=(
                            previous.model_dump() if previous is not None else None
                        ),
                        history=history,
                        on_trace_update=trace_recorder,
                    )
                except G2Vv41GenerationError as error:
                    result = dict(
                        common,
                        status="generation_failed",
                        failure_category=error.category,
                        failure_reason=str(error),
                        accepted_candidate_ids=[],
                        generation_counts=generation_counts(error.trace),
                        feedback_used_for_generation=feedback_used,
                        feedback_for_next_generation=feedback_used,
                        generation_trace_path=str(trace_relative),
                        simulation_completed=None,
                        safety_measurements=None,
                        maneuver_status=None,
                        selected_candidate=None,
                    )
                    event_log.append(dict(result, event="attempt_result"))
                    final_attempts.append(result)
                    continue
                except Exception as error:
                    result = dict(
                        common,
                        status="generation_error",
                        failure_category=type(error).__name__,
                        failure_reason=str(error),
                        accepted_candidate_ids=[],
                        feedback_used_for_generation=feedback_used,
                        generation_trace_path=str(trace_relative),
                        simulation_completed=None,
                        safety_measurements=None,
                        maneuver_status=None,
                        selected_candidate=None,
                    )
                    event_log.append(dict(result, event="attempt_result"))
                    final_attempts.append(result)
                    raise

                accepted_candidate_ids = [
                    row["scenario"]["scenario_id"]
                    for row in generation_trace
                    if row.get("status") == "accepted_feasible"
                    and isinstance(row.get("scenario"), dict)
                    and row["scenario"].get("scenario_id")
                ]
                fallback_trace = []
                try:
                    selection, fallback_rows = _selection_with_fallback(
                        candidates,
                        generation_trace,
                        self.config,
                        history,
                        previous,
                        feedback_used,
                        run_seed,
                    )
                    fallback_trace = _fallback_trace_for_log(fallback_rows)
                except NoFeasibleSelectionError as error:
                    fallback_trace = _fallback_trace_for_log(error.mutations)
                    result = dict(
                        common,
                        status="selection_failed",
                        failure_category="no_novel_feasible_candidate",
                        failure_reason=str(error),
                        accepted_candidate_ids=accepted_candidate_ids,
                        generation_counts=generation_counts(generation_trace),
                        feedback_used_for_generation=feedback_used,
                        feedback_for_next_generation=feedback_used,
                        generation_trace_path=str(trace_relative),
                        fallback_candidates=fallback_trace,
                        simulation_completed=None,
                        safety_measurements=None,
                        maneuver_status=None,
                        selected_candidate=None,
                    )
                    event_log.append(dict(result, event="attempt_result"))
                    final_attempts.append(result)
                    continue
                except Exception as error:
                    result = dict(
                        common,
                        status="selection_error",
                        failure_category=type(error).__name__,
                        failure_reason=str(error),
                        accepted_candidate_ids=accepted_candidate_ids,
                        generation_counts=generation_counts(generation_trace),
                        feedback_used_for_generation=feedback_used,
                        generation_trace_path=str(trace_relative),
                        fallback_candidates=fallback_trace,
                        simulation_completed=None,
                        safety_measurements=None,
                        maneuver_status=None,
                        selected_candidate=None,
                    )
                    event_log.append(dict(result, event="attempt_result"))
                    final_attempts.append(result)
                    raise

                scenario = selection.selected
                selected_decision = validate_candidate(scenario, self.config)
                selected_candidate = scenario.model_dump()
                if not selected_decision["feasible"]:
                    result = dict(
                        common,
                        status="execution_gate_rejected",
                        failure_category="selected_candidate_infeasible",
                        failure_reason=selected_decision["rejection_reason"],
                        accepted_candidate_ids=accepted_candidate_ids,
                        generation_counts=generation_counts(generation_trace),
                        feedback_used_for_generation=feedback_used,
                        feedback_for_next_generation=feedback_used,
                        generation_trace_path=str(trace_relative),
                        fallback_candidates=fallback_trace,
                        selection=selection.as_dict(),
                        selected_candidate=selected_candidate,
                        selected_candidate_id=scenario.scenario_id,
                        pre_execution_feasibility=selected_decision,
                        simulation_started=False,
                        simulation_completed=None,
                        safety_measurements=None,
                        maneuver_status=None,
                    )
                    event_log.append(dict(result, event="attempt_result"))
                    final_attempts.append(result)
                    continue

                try:
                    raw = execute_candidate(
                        self.simulator,
                        scenario,
                        run_seed,
                        self.config,
                    )
                except CandidateRejectedForExecution as error:
                    result = dict(
                        common,
                        status="execution_gate_rejected",
                        failure_category="pre_simulation_feasibility_rejected",
                        failure_reason=str(error),
                        accepted_candidate_ids=accepted_candidate_ids,
                        generation_counts=generation_counts(generation_trace),
                        feedback_used_for_generation=feedback_used,
                        feedback_for_next_generation=feedback_used,
                        generation_trace_path=str(trace_relative),
                        fallback_candidates=fallback_trace,
                        selection=selection.as_dict(),
                        selected_candidate=selected_candidate,
                        selected_candidate_id=scenario.scenario_id,
                        pre_execution_feasibility=error.decision,
                        simulation_started=False,
                        simulation_completed=None,
                        safety_measurements=None,
                        maneuver_status=None,
                    )
                    event_log.append(dict(result, event="attempt_result"))
                    final_attempts.append(result)
                    continue
                except Exception as error:
                    failed_feedback = _feedback_after_execution_failure(
                        scenario,
                        self.config["safety"],
                        str(error),
                    )
                    result = dict(
                        common,
                        status="simulation_failed",
                        failure_category=type(error).__name__,
                        failure_reason=str(error),
                        accepted_candidate_ids=accepted_candidate_ids,
                        generation_counts=generation_counts(generation_trace),
                        feedback_used_for_generation=feedback_used,
                        feedback_for_next_generation=failed_feedback,
                        generation_trace_path=str(trace_relative),
                        fallback_candidates=fallback_trace,
                        selection=selection.as_dict(),
                        selected_candidate=selected_candidate,
                        selected_candidate_id=scenario.scenario_id,
                        pre_execution_feasibility=selected_decision,
                        simulation_started=None,
                        execution_handoff_called=True,
                        simulation_completed=None,
                        raw_simulation=None,
                        verification=None,
                        safety_measurements=None,
                        maneuver_status=failed_feedback["maneuver_status"],
                        maneuver_completed=failed_feedback["maneuver_completed"],
                        structured_feedback=failed_feedback,
                    )
                    event_log.append(dict(result, event="attempt_result"))
                    final_attempts.append(result)
                    history.append({
                        "parameters": selected_candidate,
                        "verification": None,
                        "structured_feedback": failed_feedback,
                        "attempt_status": "simulation_failed",
                    })
                    previous = scenario
                    feedback = failed_feedback
                    continue

                try:
                    verification = verify_samples(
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
                    ).as_dict()
                    structured_feedback = build_feedback(
                        verification,
                        selected_candidate,
                        self.config["safety"],
                    ).as_dict()
                except Exception as error:
                    failed_feedback = _feedback_after_execution_failure(
                        scenario,
                        self.config["safety"],
                        "verification failed: {}".format(error),
                        raw=raw if isinstance(raw, dict) else None,
                    )
                    result = dict(
                        common,
                        status="verification_failed",
                        failure_category=type(error).__name__,
                        failure_reason=str(error),
                        accepted_candidate_ids=accepted_candidate_ids,
                        generation_counts=generation_counts(generation_trace),
                        feedback_used_for_generation=feedback_used,
                        feedback_for_next_generation=failed_feedback,
                        generation_trace_path=str(trace_relative),
                        fallback_candidates=fallback_trace,
                        selection=selection.as_dict(),
                        selected_candidate=selected_candidate,
                        selected_candidate_id=scenario.scenario_id,
                        pre_execution_feasibility=selected_decision,
                        simulation_started=True,
                        simulation_completed=raw.get("completed"),
                        raw_simulation=raw,
                        verification=None,
                        safety_measurements=None,
                        maneuver_status=failed_feedback["maneuver_status"],
                        maneuver_completed=failed_feedback["maneuver_completed"],
                        structured_feedback=failed_feedback,
                    )
                    event_log.append(dict(result, event="attempt_result"))
                    final_attempts.append(result)
                    history.append({
                        "parameters": selected_candidate,
                        "verification": None,
                        "structured_feedback": failed_feedback,
                        "attempt_status": "verification_failed",
                    })
                    previous = scenario
                    feedback = failed_feedback
                    continue

                if not verification["simulation_completed"]:
                    status = "simulation_incomplete"
                elif structured_feedback["maneuver_status"] in {
                    "incomplete",
                    "failed",
                }:
                    status = "simulation_completed_maneuver_incomplete"
                elif structured_feedback["maneuver_status"] == "unknown":
                    status = "simulation_completed_maneuver_unknown"
                elif verification["valid"]:
                    status = "completed"
                else:
                    status = "invalid_completed"
                structured_feedback = dict(structured_feedback)
                result = dict(
                    common,
                    status=status,
                    accepted_candidate_ids=accepted_candidate_ids,
                    generation_counts=generation_counts(generation_trace),
                    feedback_used_for_generation=feedback_used,
                    feedback_for_next_generation=structured_feedback,
                    generation_trace_path=str(trace_relative),
                    fallback_candidates=fallback_trace,
                    selection=selection.as_dict(),
                    selected_candidate=selected_candidate,
                    selected_candidate_id=scenario.scenario_id,
                    pre_execution_feasibility=selected_decision,
                    simulation_started=True,
                    simulation_completed=verification["simulation_completed"],
                    verification_valid=verification["valid"],
                    safety_measurements=_measurement_snapshot(verification),
                    maneuver_status=structured_feedback["maneuver_status"],
                    maneuver_completed=structured_feedback["maneuver_completed"],
                    feedback_outcome=structured_feedback["feedback_outcome"],
                    verification=verification,
                    structured_feedback=structured_feedback,
                    raw_simulation=raw,
                )
                event_log.append(dict(result, event="attempt_result"))
                final_attempts.append(result)
                history.append({
                    "parameters": selected_candidate,
                    "verification": verification,
                    "structured_feedback": structured_feedback,
                    "attempt_status": status,
                })
                previous = scenario
                feedback = structured_feedback

                valid_completed = sum(
                    row.get("verification_valid") is True
                    and row.get("simulation_completed") is True
                    for row in final_attempts
                )
                if (
                    target_completed is not None
                    and valid_completed >= target_completed
                ):
                    break

            summary = self._summary(
                master_seed,
                attempts,
                final_attempts,
                config_hash,
                target_completed,
            )
            event_log.append(dict(
                self._base_event(
                    (
                        "target_completed_reached"
                        if (
                            target_completed is not None
                            and summary["valid_verifications"] >= target_completed
                        )
                        else "experiment_completed"
                    ),
                    master_seed,
                    None,
                    None,
                    config_hash,
                ),
                summary=summary,
            ))
            _write_summary_exclusive(experiment_root, summary)
        except KeyboardInterrupt:
            if active_attempt_index is not None and not any(
                row.get("attempt_index") == active_attempt_index
                for row in final_attempts
            ):
                run_seed = _attempt_seed(master_seed, active_attempt_index)
                trace_relative = Path("generation_traces") / (
                    "attempt-{:04d}-seed-{}.jsonl".format(
                        active_attempt_index, run_seed
                    )
                )
                common = self._base_event(
                    "attempt",
                    master_seed,
                    run_seed,
                    active_attempt_index,
                    config_hash,
                )
                trace = self.generator.last_trace
                result = dict(
                    common,
                    event="attempt_result",
                    status="interrupted",
                    failure_category="keyboard_interrupt",
                    failure_reason="Execution interrupted by KeyboardInterrupt",
                    generation_counts=generation_counts(trace),
                    generation_trace_path=str(trace_relative),
                    simulation_started=None,
                    simulation_completed=None,
                    verification_valid=None,
                    safety_measurements=None,
                    selected_candidate=None,
                )
                event_log.append(result)
                final_attempts.append(result)
            summary = self._summary(
                master_seed,
                attempts,
                final_attempts,
                config_hash,
                target_completed,
                interrupted=True,
            )
            event_log.append(dict(
                self._base_event(
                    "experiment_interrupted",
                    master_seed,
                    None,
                    active_attempt_index,
                    config_hash,
                ),
                summary=summary,
            ))
            _write_summary_exclusive(experiment_root, summary)
            raise
        finally:
            event_log.close()
        return experiment_root

    def _summary(
        self,
        master_seed: int,
        attempts_requested: int,
        records: Sequence[Dict[str, Any]],
        config_hash: str,
        target_completed: Optional[int] = None,
        interrupted: bool = False,
    ) -> Dict[str, Any]:
        status_counts = {}
        for row in records:
            status_counts[row["status"]] = status_counts.get(row["status"], 0) + 1
        total_generation = {
            "request_count": 0,
            "response_count": 0,
            "rejection_event_count": 0,
            "request_failure_count": 0,
            "retry_request_count": 0,
            "second_call_request_count": 0,
        }
        for row in records:
            counts = row.get("generation_counts", {})
            for key in total_generation:
                total_generation[key] += int(counts.get(key, 0))
        completed_simulations = sum(
            row.get("simulation_completed") is True for row in records
        )
        valid_verifications = sum(
            row.get("verification_valid") is True
            and row.get("simulation_completed") is True
            for row in records
        )
        if interrupted:
            status = "interrupted"
        elif target_completed is not None and valid_verifications >= target_completed:
            status = "target_completed_reached"
        else:
            status = (
                "completed"
                if len(records) == attempts_requested
                else "incomplete"
            )
        return {
            "experiment_id": self.experiment_id,
            "status": status,
            "master_seed": int(master_seed),
            "attempts_requested": int(attempts_requested),
            "target_valid_completed_simulations": (
                int(target_completed) if target_completed is not None else None
            ),
            "attempt_results_recorded": len(records),
            "attempt_status_counts": status_counts,
            "carla_simulations_completed": completed_simulations,
            "valid_verifications": valid_verifications,
            "generation_accounting": total_generation,
            "configuration_sha256": config_hash,
            "safety_thresholds": {
                key: self.config["safety"][key]
                for key in (
                    "critical_ttc_threshold_s",
                    "near_critical_ttc_threshold_s",
                    "small_distance_threshold_m",
                )
            },
            "selection_weights": dict(
                self.config["g2v_v4_1"]["selection_weights"]
            ),
            "pilot_or_full_experiment_claim": False,
        }
