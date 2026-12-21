"""Bounded V4 JSON generation with durable, classified candidate traces."""
from __future__ import annotations

import json
import hashlib
import time
from typing import Any, Callable, Dict, List, Optional, Tuple

from src.llm.prompts import scenario_prompt
from src.scenario.schema import CutInScenario
from src.scenario.validator import validate_scenario
from .validation import validate_candidate


class G2Vv4GenerationError(RuntimeError):
    def __init__(self, message: str, trace: List[Dict[str, Any]], category: str):
        RuntimeError.__init__(self, message)
        self.trace = trace
        self.category = category


class G2Vv4Generator:
    def __init__(self, client: Any, config: Dict[str, Any]):
        self.client = client
        self.config = config
        self.last_trace: List[Dict[str, Any]] = []

    def _validate(self, payload: Any) -> CutInScenario:
        if isinstance(payload, str):
            payload = json.loads(payload)
        if not isinstance(payload, dict):
            raise ValueError("llm_response_not_object")
        scenario = validate_scenario(payload)
        decision = validate_candidate(scenario, self.config)
        if not decision["feasible"]:
            raise ValueError("candidate_feasibility: {}".format(decision["rejection_reason"]))
        return scenario

    @staticmethod
    def _classify(error: Exception) -> str:
        message = str(error).lower()
        if "timed out" in message or isinstance(error, TimeoutError):
            return "llm_timeout"
        if (
            "not valid json" in message
            or "invalid json" in message
            or type(error).__name__ == "JSONDecodeError"
        ):
            return "json_parse_error"
        if "predicted cut-in gap" in message or "kinematic_feasibility" in message:
            return "joint_kinematic_feasibility_failure"
        if "outside_config" in message or "configured_bounds" in message:
            return "scenario_configuration_invalid"
        if "scenario" in message or "validation" in message:
            return "scenario_schema_invalid"
        return "llm_request_or_generation_error"

    def generate_candidates(
        self,
        seed: int,
        limit: int,
        feedback: Optional[Dict[str, Any]] = None,
        previous: Optional[Dict[str, Any]] = None,
        history: Optional[List[Dict[str, Any]]] = None,
        on_trace_update: Optional[Callable[[Dict[str, Any]], None]] = None,
    ) -> Tuple[List[CutInScenario], List[Dict[str, Any]]]:
        settings = self.config["g2v_v4"]
        retries = int(settings["retries_per_candidate"])
        deadline_seconds = float(settings["generation_deadline_seconds"])
        started = time.monotonic()
        trace: List[Dict[str, Any]] = []
        candidates: List[CutInScenario] = []

        def record(row: Dict[str, Any]) -> None:
            trace.append(row)
            self.last_trace = list(trace)
            if on_trace_update is not None:
                on_trace_update(dict(row))

        max_candidates = int(settings["candidate_limit"])
        if limit < 1 or limit > max_candidates:
            raise ValueError("candidate limit must be between 1 and {}".format(max_candidates))

        for candidate_index in range(limit):
            accepted = False
            for retry_index in range(retries + 1):
                if time.monotonic() - started >= deadline_seconds:
                    record({
                        "candidate_index": candidate_index,
                        "retry_index": retry_index,
                        "status": "generation_deadline_exceeded",
                        "category": "generation_timeout",
                    })
                    raise G2Vv4GenerationError(
                        "V4 candidate batch exceeded its generation deadline",
                        trace,
                        "generation_timeout",
                    )

                prompt = scenario_prompt(
                    self.config,
                    previous=previous,
                    verification=feedback,
                    diagnosis=feedback,
                    history=history,
                )
                prompt += "\nV4 structured feedback (if present):\n{}\n".format(
                    json.dumps(feedback, sort_keys=True, allow_nan=False)
                    if feedback is not None else "null"
                )
                prompt += (
                    "This candidate batch uses deterministic seed {}. Generate candidate {} of {}. "
                    "Respect bounded adaptation guidance. "
                    "A candidate failing schema, configured bounds, or the strict "
                    "predicted cut-in gap > 2.0 m is rejected."
                ).format(seed, candidate_index + 1, limit)
                try:
                    remaining = max(0.1, deadline_seconds - (time.monotonic() - started))
                    raw = self.client.generate_json(
                        prompt,
                        timeout_seconds=min(
                            float(self.config["ollama"]["timeout_seconds"]),
                            remaining,
                        ),
                    )
                    candidate = self._validate(raw)
                    stable_id_payload = "{}:{}:{}:{}".format(
                        seed,
                        candidate_index,
                        retry_index,
                        json.dumps(
                            {
                                key: getattr(candidate, key)
                                for key in (
                                    "ego_speed_kmh",
                                    "npc_speed_kmh",
                                    "initial_distance_m",
                                    "cut_in_time_s",
                                )
                            },
                            sort_keys=True,
                        ),
                    )
                    stable_id = hashlib.sha256(
                        stable_id_payload.encode("utf-8")
                    ).hexdigest()[:16]
                    candidate = candidate.model_copy(
                        update={"scenario_id": "g2v4-{}".format(stable_id)}
                    )
                    payload = candidate.model_dump()
                    record({
                        "candidate_index": candidate_index,
                        "retry_index": retry_index,
                        "retry_count": retry_index,
                        "status": "accepted_feasible",
                        "scenario": payload,
                        "generation_reliability": 1.0 / float(retry_index + 1),
                    })
                    candidates.append(candidate)
                    accepted = True
                    break
                except (TypeError, ValueError, RuntimeError, TimeoutError) as error:
                    category = self._classify(error)
                    record({
                        "candidate_index": candidate_index,
                        "retry_index": retry_index,
                        "status": "rejected",
                        "category": category,
                        "error_type": type(error).__name__,
                        "reason": str(error),
                    })
            if not accepted:
                continue

        self.last_trace = trace
        if not candidates:
            categories = [row.get("category") for row in trace if row.get("status") == "rejected"]
            category = (
                "joint_kinematic_feasibility_failure"
                if categories and all(item == "joint_kinematic_feasibility_failure" for item in categories)
                else "candidate_generation_failure"
            )
            raise G2Vv4GenerationError(
                "No candidate passed V4 parsing, schema, bounds, and feasibility gates",
                trace,
                category,
            )
        return candidates, trace
