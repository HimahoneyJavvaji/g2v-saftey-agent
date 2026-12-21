"""LLM-only and proposed candidate generators."""

from __future__ import annotations

from copy import deepcopy
import time
from typing import Any, Callable, Dict, List, Optional, Tuple
from uuid import uuid4

from src.feedback.memory import ScenarioMemory
from src.llm.client import OllamaClient
from src.llm.prompts import scenario_prompt

from .schema import CutInScenario
from .validator import validate_scenario


class CandidateGenerationError(RuntimeError):
    """Raised when a bounded candidate batch yields no valid scenario."""

    def __init__(self, message: str, trace: List[Dict[str, Any]]) -> None:
        super().__init__(message)
        self.trace = trace


def normalize_scenario_data(data: Dict[str, Any]) -> Dict[str, Any]:
    """Normalize common LLM variations into the project schema."""

    normalized = dict(data)

    scenario_type = normalized.get("scenario_type")

    scenario_type_aliases = {
        "candidate_vehicle_cut_in": "cut_in",
        "vehicle_cut_in": "cut_in",
        "cut-in": "cut_in",
        "cut in": "cut_in",
        "cut_in_scenario": "cut_in",
        "cut-in-scenario": "cut_in",
    }

    if scenario_type in scenario_type_aliases:
        normalized["scenario_type"] = scenario_type_aliases[scenario_type]

    return normalized


class LLMGenerator:
    """Generate validated driving scenarios using an LLM."""

    def __init__(
        self,
        client: OllamaClient,
        config: Dict[str, Any],
        memory: Optional[ScenarioMemory] = None,
    ) -> None:
        self.client = client
        self.config = config
        self.memory = memory
        self.last_attempt_count = 0
        self.last_retry_count = 0
        self.generation_trace: List[Dict[str, Any]] = []

    def generate(
        self,
        previous: Optional[Dict[str, Any]] = None,
        verification: Optional[Dict[str, Any]] = None,
        diagnosis: Optional[Dict[str, Any]] = None,
        history: Optional[List[Dict[str, Any]]] = None,
        on_trace_update: Optional[
            Callable[[List[Dict[str, Any]]], None]
        ] = None,
    ) -> CutInScenario:
        """Generate, normalize, validate, and optionally de-duplicate a scenario."""

        retries = int(self.config["ollama"]["max_retries"])
        improved = self.config.get("improved_proposed", {})
        candidate_limit = int(improved.get("candidate_generation_limit", retries + 1))
        if candidate_limit < 1:
            candidate_limit = 1
        attempt_limit = min(retries + 1, candidate_limit)
        last_error: Optional[Exception] = None
        self.last_attempt_count = 0
        self.last_retry_count = 0
        self.generation_trace = []

        for attempt_index in range(attempt_limit):
            self.last_attempt_count = attempt_index + 1
            self.last_retry_count = attempt_index
            trace_row: Dict[str, Any] = {
                "candidate_index": attempt_index,
                "status": "in_progress",
            }
            self.generation_trace.append(trace_row)
            if on_trace_update is not None:
                on_trace_update(deepcopy(self.generation_trace))
            try:
                prompt = scenario_prompt(
                    self.config,
                    previous,
                    verification,
                    diagnosis,
                    history,
                )

                raw_data = self.client.generate_json(prompt)

                if not isinstance(raw_data, dict):
                    raise ValueError(
                        "LLM response must be a JSON object."
                    )

                data = normalize_scenario_data(raw_data)

                scenario = validate_scenario(data)
                self._validate_config_bounds(scenario)
                scenario.scenario_id = str(uuid4())

                # Duplicate rejection is used only when a memory object
                # is explicitly provided. This allows the LLM-only baseline
                # to generate independently while the proposed method can
                # remain history-aware.
                if self.memory is not None:
                    recent_history_size = int(
                        self.config["experiment"]["recent_history_size"]
                    )

                    if self.memory.is_duplicate(
                        scenario.model_dump(),
                        recent_history_size,
                    ):
                        last_error = ValueError(
                            "candidate is too similar to recent scenario"
                        )
                        trace_row.update(
                            {
                                "status": "rejected_duplicate",
                                "scenario": scenario.model_dump(),
                                "error": str(last_error),
                            }
                        )
                        if on_trace_update is not None:
                            on_trace_update(deepcopy(self.generation_trace))
                        continue

                trace_row.update(
                    {
                        "status": "validated",
                        "scenario": scenario.model_dump(),
                    }
                )
                if on_trace_update is not None:
                    on_trace_update(deepcopy(self.generation_trace))
                return scenario

            except Exception as exc:
                last_error = exc
                trace_row.update(
                    {
                        "status": "rejected",
                        "error_type": type(exc).__name__,
                        "error": str(exc),
                    }
                )
                if on_trace_update is not None:
                    on_trace_update(deepcopy(self.generation_trace))

        raise CandidateGenerationError(
            "LLM scenario generation failed after retries: {}".format(last_error),
            list(self.generation_trace),
        )

    def generate_candidates(
        self,
        limit: Optional[int] = None,
        previous: Optional[Dict[str, Any]] = None,
        verification: Optional[Dict[str, Any]] = None,
        diagnosis: Optional[Dict[str, Any]] = None,
        history: Optional[List[Dict[str, Any]]] = None,
        on_trace_update: Optional[
            Callable[[List[Dict[str, Any]]], None]
        ] = None,
    ) -> Tuple[List[CutInScenario], List[Dict[str, Any]]]:
        """Return several independently validated proposals and their full trace."""
        retries = int(self.config["ollama"]["max_retries"])
        configured_limit = int(
            self.config.get("improved_proposed", {}).get(
                "candidate_generation_limit",
                retries + 1,
            )
        )
        candidate_limit = min(
            max(1, int(limit if limit is not None else configured_limit)),
            max(1, retries + 1),
        )
        timeout = float(
            self.config.get("improved_proposed", {}).get(
                "per_attempt_generation_timeout_s",
                0.0,
            )
        )
        started = time.monotonic()
        deadline = started + timeout if timeout > 0 else None
        candidates: List[CutInScenario] = []
        trace: List[Dict[str, Any]] = []
        failures = 0
        self.last_attempt_count = 0
        self.last_retry_count = 0
        self.generation_trace = []

        for candidate_index in range(candidate_limit):
            if deadline is not None and time.monotonic() >= deadline:
                trace.append(
                    {
                        "candidate_index": candidate_index,
                        "status": "generation_deadline_exceeded",
                        "error": "Candidate generation deadline elapsed",
                    }
                )
                failures += 1
                if on_trace_update is not None:
                    on_trace_update(deepcopy(trace))
                break

            prompt = scenario_prompt(
                self.config,
                previous,
                verification,
                diagnosis,
                history,
            )
            prompt += (
                "\nPropose candidate {} of {}. Explore a meaningfully distinct "
                "bounded parameter configuration from the recent candidates "
                "while following any supplied verification guidance."
            ).format(candidate_index + 1, candidate_limit)
            self.last_attempt_count += 1
            trace_row = {
                "candidate_index": candidate_index,
                "status": "in_progress",
            }
            trace.append(trace_row)
            if on_trace_update is not None:
                on_trace_update(deepcopy(trace))
            try:
                request_timeout = float(self.config["ollama"]["timeout_seconds"])
                if deadline is not None:
                    request_timeout = min(
                        request_timeout,
                        max(0.01, deadline - time.monotonic()),
                    )
                if isinstance(self.client, OllamaClient):
                    raw_data = self.client.generate_json(
                        prompt,
                        timeout_seconds=request_timeout,
                    )
                else:
                    raw_data = self.client.generate_json(prompt)
                if not isinstance(raw_data, dict):
                    raise ValueError("LLM response must be a JSON object.")
                scenario = validate_scenario(normalize_scenario_data(raw_data))
                self._validate_config_bounds(scenario)
                scenario.scenario_id = str(uuid4())
                candidates.append(scenario)
                trace_row.update(
                    {
                        "status": "validated",
                        "scenario": scenario.model_dump(),
                    }
                )
            except Exception as exc:
                failures += 1
                trace_row.update(
                    {
                        "status": "rejected",
                        "error_type": type(exc).__name__,
                        "error": str(exc),
                    }
                )
            if on_trace_update is not None:
                on_trace_update(deepcopy(trace))
            if deadline is not None and time.monotonic() >= deadline:
                break

        self.last_retry_count = failures
        self.generation_trace = trace
        if not candidates:
            raise CandidateGenerationError(
                "LLM candidate batch produced no valid scenario after {} "
                "request(s)".format(self.last_attempt_count),
                trace,
            )
        return candidates, trace

    def _validate_config_bounds(self, scenario: CutInScenario) -> None:
        bounds = self.config["scenario"]["bounds"]
        for field, interval in bounds.items():
            value = float(getattr(scenario, field))
            low, high = (float(bound) for bound in interval)
            if not low <= value <= high:
                raise ValueError(
                    f"{field}={value} is outside configured bounds [{low}, {high}]"
                )
        scenario_config = self.config["scenario"]
        for field in ("traffic_density", "weather"):
            allowed = scenario_config[field]
            if getattr(scenario, field) not in allowed:
                raise ValueError(
                    f"{field}={getattr(scenario, field)!r} is not in configured values {allowed}"
                )
        for field in ("ego_lane", "npc_lane"):
            if getattr(scenario, field) != scenario_config[field]:
                raise ValueError(
                    f"{field}={getattr(scenario, field)} does not match configured lane {scenario_config[field]}"
                )