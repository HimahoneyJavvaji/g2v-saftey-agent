"""Bounded generation, internal IDs, strict gates, and per-response tracing."""
from __future__ import annotations

import hashlib
import json
import time
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from src.scenario.schema import CutInScenario
from src.scenario.validator import validate_scenario

from .client import OllamaTransportError
from .config import validate_config
from .ids import deterministic_scenario_id, parameter_vector
from .prompt import PROMPT_VERSION, build_generation_prompt
from .validation import validate_candidate


class G2Vv41GenerationError(RuntimeError):
    def __init__(self, message: str, trace: List[Dict[str, Any]], category: str):
        RuntimeError.__init__(self, message)
        self.trace = trace
        self.category = category


class _CandidateRejected(ValueError):
    def __init__(
        self,
        message: str,
        category: str,
        parsed_candidate: Optional[Dict[str, Any]],
        feasibility: Dict[str, Any],
    ):
        ValueError.__init__(self, message)
        self.category = category
        self.parsed_candidate = parsed_candidate
        self.feasibility = feasibility


def _raw_text(raw: Any) -> Optional[str]:
    if raw is None:
        return None
    if isinstance(raw, str):
        return raw
    try:
        return json.dumps(raw, sort_keys=True, ensure_ascii=False, allow_nan=False)
    except (TypeError, ValueError):
        return repr(raw)


def generation_counts(trace: Sequence[Dict[str, Any]]) -> Dict[str, int]:
    requests = [row for row in trace if row.get("request_made") is True]
    responses = [row for row in trace if row.get("response_received") is True]
    return {
        "request_count": len(requests),
        "response_count": len(responses),
        "rejection_event_count": sum(
            row.get("status") == "rejected" and row.get("response_received") is True
            for row in trace
        ),
        "request_failure_count": sum(
            row.get("status") in {"rejected", "interrupted"}
            and row.get("request_made") is not True
            and row.get("response_received") is not True
            for row in trace
        ),
        "retry_request_count": sum(int(row.get("retry_index", 0)) > 0 for row in requests),
        "second_call_request_count": sum(int(row.get("retry_index", 0)) == 1 for row in requests),
    }


class G2Vv41Generator:
    def __init__(self, client: Any, config: Dict[str, Any]):
        self.client = client
        self.config = validate_config(config)
        self.last_trace: List[Dict[str, Any]] = []

    def _parse_and_validate(
        self,
        raw: Any,
        master_seed: int,
        candidate_index: int,
        retry_index: int,
    ) -> Tuple[CutInScenario, Dict[str, Any], Dict[str, Any]]:
        if isinstance(raw, str):
            try:
                payload = json.loads(raw)
            except json.JSONDecodeError as error:
                raise _CandidateRejected(
                    "invalid_json: {}".format(error),
                    "json_parse_error",
                    None,
                    validate_candidate({}, self.config),
                )
        else:
            payload = raw
        if not isinstance(payload, dict):
            raise _CandidateRejected(
                "llm_response_not_object",
                "scenario_schema_invalid",
                None,
                validate_candidate({}, self.config),
            )

        parsed = dict(payload)
        scenario_payload = dict(payload)
        scenario_payload.pop("scenario_id", None)
        try:
            candidate = validate_scenario(scenario_payload)
        except (TypeError, ValueError) as error:
            feasibility = validate_candidate(scenario_payload, self.config)
            category = (
                "scenario_configuration_invalid"
                if any(
                    marker in str(error).lower()
                    for marker in ("greater than", "less than", "ge=", "le=")
                )
                else "scenario_schema_invalid"
            )
            raise _CandidateRejected(
                str(error),
                category,
                parsed,
                feasibility,
            )

        decision = validate_candidate(candidate, self.config)
        if not decision["feasible"]:
            reason = decision["rejection_reason"] or "candidate rejected by validator"
            category = (
                "joint_kinematic_feasibility_failure"
                if not decision["kinematic_feasibility"]["feasible"]
                else "scenario_configuration_invalid"
            )
            raise _CandidateRejected(reason, category, parsed, decision)

        generated_id = deterministic_scenario_id(
            master_seed,
            candidate_index,
            retry_index,
            candidate,
        )
        candidate = candidate.model_copy(update={"scenario_id": generated_id})
        return candidate, parsed, decision

    def generate_candidates(
        self,
        master_seed: int,
        limit: int,
        feedback: Optional[Dict[str, Any]] = None,
        previous: Optional[Dict[str, Any]] = None,
        history: Optional[List[Dict[str, Any]]] = None,
        on_trace_update: Optional[Callable[[Dict[str, Any]], None]] = None,
    ) -> Tuple[List[CutInScenario], List[Dict[str, Any]]]:
        settings = self.config["g2v_v4_1"]
        retries = int(settings["retries_per_candidate"])
        deadline_seconds = float(settings["generation_deadline_seconds"])
        max_candidates = int(settings["candidate_limit"])
        if limit < 1 or limit > max_candidates:
            raise ValueError("candidate limit must be between 1 and {}".format(max_candidates))

        started = time.monotonic()
        trace = []
        candidates = []
        used_ids = {}

        def record(row: Dict[str, Any]) -> None:
            trace.append(row)
            self.last_trace = list(trace)
            if on_trace_update is not None:
                on_trace_update(dict(row))

        for candidate_index in range(limit):
            accepted = False
            previous_rejection = None
            for retry_index in range(retries + 1):
                if time.monotonic() - started >= deadline_seconds:
                    record({
                        "candidate_index": candidate_index,
                        "retry_index": retry_index,
                        "request_made": False,
                        "status": "generation_deadline_exceeded",
                        "accepted": False,
                        "category": "generation_timeout",
                        "reason": "generation_deadline_exceeded",
                        "config_version": self.config["version"],
                        "prompt_version": PROMPT_VERSION,
                    })
                    break

                prompt = build_generation_prompt(
                    self.config,
                    master_seed,
                    candidate_index,
                    limit,
                    feedback=feedback,
                    previous=previous,
                    history=history,
                    retry_rejection=previous_rejection,
                )
                prompt_hash = hashlib.sha256(prompt.encode("utf-8")).hexdigest()
                request_id = "{}-{}-{}".format(
                    int(master_seed), candidate_index, retry_index
                )
                timeout = min(
                    float(self.config["ollama"]["timeout_seconds"]),
                    max(0.1, deadline_seconds - (time.monotonic() - started)),
                )
                raw = None
                parsed = None
                feasibility = validate_candidate({}, self.config)
                record({
                    "event": "request_started",
                    "request_id": request_id,
                    "candidate_index": candidate_index,
                    "retry_index": retry_index,
                    "request_made": True,
                    "response_received": False,
                    "status": "request_started",
                    "prompt": prompt,
                    "prompt_hash": prompt_hash,
                    "prompt_version": PROMPT_VERSION,
                    "config_version": self.config["version"],
                    "timeout_seconds": timeout,
                })
                try:
                    raw = self.client.generate_text(prompt, timeout_seconds=timeout)
                    candidate, parsed, feasibility = self._parse_and_validate(
                        raw,
                        master_seed,
                        candidate_index,
                        retry_index,
                    )
                    vector = parameter_vector(candidate)
                    existing = used_ids.get(candidate.scenario_id)
                    if existing is not None and existing != vector:
                        raise ValueError("deterministic scenario ID collision")
                    used_ids[candidate.scenario_id] = vector
                    row = {
                        "event": "response_received",
                        "request_id": request_id,
                        "candidate_index": candidate_index,
                        "retry_index": retry_index,
                        "request_made": False,
                        "response_received": True,
                        "status": "accepted_feasible",
                        "accepted": True,
                        "raw_response": _raw_text(raw),
                        "parsed_candidate": parsed,
                        "scenario": candidate.model_dump(),
                        "prompt_hash": prompt_hash,
                        "prompt_version": PROMPT_VERSION,
                        "config_version": self.config["version"],
                        "validation_category": "accepted",
                        "rejection_reason": None,
                        "feasibility_inputs": feasibility["feasibility_inputs"],
                        "computed_gap_at_cut_in_m": feasibility[
                            "predicted_gap_at_cut_in_m"
                        ],
                        "generation_reliability": 1.0 / float(retry_index + 1),
                    }
                    record(row)
                    candidates.append(candidate)
                    accepted = True
                    break
                except KeyboardInterrupt as error:
                    record({
                        "event": "request_interrupted",
                        "request_id": request_id,
                        "candidate_index": candidate_index,
                        "retry_index": retry_index,
                        "request_made": False,
                        "response_received": False,
                        "status": "interrupted",
                        "accepted": False,
                        "prompt_hash": prompt_hash,
                        "prompt_version": PROMPT_VERSION,
                        "config_version": self.config["version"],
                        "validation_category": "generation_interrupted",
                        "rejection_reason": str(error) or "KeyboardInterrupt",
                    })
                    raise
                except (TypeError, ValueError, RuntimeError, TimeoutError, OSError) as error:
                    candidate_rejection = (
                        error if isinstance(error, _CandidateRejected) else None
                    )
                    if candidate_rejection is not None:
                        parsed = candidate_rejection.parsed_candidate
                        feasibility = candidate_rejection.feasibility
                        category = candidate_rejection.category
                    elif "timed out" in str(error).lower() or isinstance(error, TimeoutError):
                        category = "llm_timeout"
                    elif isinstance(error, OllamaTransportError):
                        category = "llm_transport_error"
                    else:
                        category = "llm_request_or_generation_error"
                    reason = str(error)
                    raw_for_trace = getattr(error, "raw_response", None)
                    if raw_for_trace is None:
                        raw_for_trace = raw
                    response_received = (
                        raw is not None
                        or (
                            getattr(error, "raw_response", None) is not None
                            and not isinstance(error, OllamaTransportError)
                        )
                    )
                    row = {
                        "event": "response_rejected" if response_received else "request_failed",
                        "request_id": request_id,
                        "candidate_index": candidate_index,
                        "retry_index": retry_index,
                        "request_made": False,
                        "response_received": response_received,
                        "status": "rejected",
                        "accepted": False,
                        "raw_response": _raw_text(raw_for_trace),
                        "parsed_candidate": parsed,
                        "scenario": None,
                        "prompt_hash": prompt_hash,
                        "prompt_version": PROMPT_VERSION,
                        "config_version": self.config["version"],
                        "validation_category": category,
                        "rejection_reason": reason,
                        "feasibility_inputs": feasibility.get("feasibility_inputs"),
                        "computed_gap_at_cut_in_m": feasibility.get(
                            "predicted_gap_at_cut_in_m"
                        ),
                        "generation_reliability": None,
                    }
                    record(row)
                    previous_rejection = {
                        "parsed_candidate": parsed,
                        "computed_gap_at_cut_in_m": row[
                            "computed_gap_at_cut_in_m"
                        ],
                        "rejection_reason": reason,
                        "validation_category": category,
                    }
            if not accepted:
                continue

        if not candidates:
            categories = [
                row.get("validation_category")
                for row in trace
                if row.get("status") == "rejected"
            ]
            category = (
                "joint_kinematic_feasibility_failure"
                if categories
                and all(
                    item == "joint_kinematic_feasibility_failure"
                    for item in categories
                )
                else "candidate_generation_failure"
            )
            raise G2Vv41GenerationError(
                "No candidate passed V4.1 parsing, schema, bounds, and strict feasibility gates",
                trace,
                category,
            )
        self.last_trace = list(trace)
        return candidates, trace
