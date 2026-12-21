"""Safety-verification-guided semantic mutation utilities."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Union

from src.feedback.diagnosis import SafetyDiagnosis
from .schema import CutInScenario


@dataclass(frozen=True)
class MutationGuidance:
    """Structured guidance passed from diagnosis to the LLM."""

    dimension: str
    direction: str
    step_fraction: float
    reasoning: str

    def as_dict(self) -> Dict[str, Any]:
        return {
            "dimension": self.dimension,
            "direction": self.direction,
            "step_fraction": self.step_fraction,
            "reasoning": self.reasoning,
        }


def _value(
    diagnosis: Union[SafetyDiagnosis, Dict[str, Any]],
    key: str,
) -> Any:
    """Read a diagnosis field from either a dataclass or dictionary."""

    if isinstance(diagnosis, SafetyDiagnosis):
        return getattr(diagnosis, key)

    return diagnosis[key]


def _bounded_step(
    current: float,
    low: float,
    high: float,
    direction: str,
    fraction: float,
) -> float:
    """Apply a bounded deterministic numeric step."""

    if direction not in {"increase", "decrease"}:
        raise ValueError(
            f"Unsupported mutation direction: {direction}"
        )

    step = (high - low) * fraction

    if direction == "increase":
        proposed = current + step
    else:
        proposed = current - step

    return max(
        low,
        min(high, proposed),
    )


def mutation_guidance(
    diagnosis: Union[SafetyDiagnosis, Dict[str, Any]],
    config: Dict[str, Any],
) -> MutationGuidance:
    """
    Convert deterministic safety diagnosis into structured guidance
    for the LLM.

    This function does NOT create the next scenario.

    The LLM receives this guidance and generates the next scenario.
    """

    dimension = _value(
        diagnosis,
        "recommended_mutation_dimension",
    )

    direction = _value(
        diagnosis,
        "mutation_direction",
    )

    safety_class = _value(
        diagnosis,
        "safety_class",
    )

    reasoning = _value(
        diagnosis,
        "reasoning",
    )

    bounds = config["scenario"]["bounds"]

    if dimension not in bounds:
        raise ValueError(
            "Mutation dimension is not a bounded scenario field: "
            f"{dimension}"
        )

    if direction not in {"increase", "decrease"}:
        raise ValueError(
            f"Unsupported mutation direction: {direction}"
        )

    step_fraction = float(
        config["mutation"]["step_sizes"][safety_class]
    )

    return MutationGuidance(
        dimension=dimension,
        direction=direction,
        step_fraction=step_fraction,
        reasoning=reasoning,
    )


def mutate_scenario(
    scenario: CutInScenario,
    diagnosis: Union[SafetyDiagnosis, Dict[str, Any]],
    config: Dict[str, Any],
) -> CutInScenario:
    """
    Apply one deterministic bounded mutation.

    This function is retained for backward compatibility and unit tests.

    The proposed experimental method does NOT use this function to
    generate its next scenario. The proposed method uses
    mutation_guidance() and then asks the LLM to generate the next
    scenario.
    """

    dimension = _value(
        diagnosis,
        "recommended_mutation_dimension",
    )

    direction = _value(
        diagnosis,
        "mutation_direction",
    )

    safety_class = _value(
        diagnosis,
        "safety_class",
    )

    bounds = config["scenario"]["bounds"]

    if dimension not in bounds:
        raise ValueError(
            "Mutation dimension is not a bounded scenario field: "
            f"{dimension}"
        )

    if dimension not in type(scenario).model_fields:
        raise ValueError(
            "Mutation dimension is not a scenario field: "
            f"{dimension}"
        )

    low, high = (
        float(value)
        for value in bounds[dimension]
    )

    step_fraction = float(
        config["mutation"]["step_sizes"][safety_class]
    )

    data = scenario.model_dump()

    data[dimension] = _bounded_step(
        float(data[dimension]),
        low,
        high,
        direction,
        step_fraction,
    )

    # Let Pydantic generate a new scenario ID.
    data.pop("scenario_id", None)

    return CutInScenario(**data)