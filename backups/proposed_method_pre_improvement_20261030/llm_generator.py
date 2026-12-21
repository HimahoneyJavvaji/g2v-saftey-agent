"""LLM-only and proposed candidate generators."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from src.feedback.memory import ScenarioMemory
from src.llm.client import OllamaClient
from src.llm.prompts import scenario_prompt

from .schema import CutInScenario
from .validator import validate_scenario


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

    def generate(
        self,
        previous: Optional[Dict[str, Any]] = None,
        verification: Optional[Dict[str, Any]] = None,
        diagnosis: Optional[Dict[str, Any]] = None,
        history: Optional[List[Dict[str, Any]]] = None,
    ) -> CutInScenario:
        """Generate, normalize, validate, and optionally de-duplicate a scenario."""

        retries = int(self.config["ollama"]["max_retries"])
        last_error: Optional[Exception] = None

        for _ in range(retries + 1):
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
                        continue

                return scenario

            except Exception as exc:
                last_error = exc

        raise RuntimeError(
            f"LLM scenario generation failed after retries: {last_error}"
        )