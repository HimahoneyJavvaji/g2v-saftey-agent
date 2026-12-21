"""Validated handoff boundary for any future simulator adapter."""
from __future__ import annotations

from typing import Any, Dict

from .validation import validate_candidate


class CandidateRejectedForExecution(ValueError):
    def __init__(self, decision: Dict[str, Any]):
        ValueError.__init__(
            self,
            "Candidate rejected immediately before simulation: {}".format(
                decision["rejection_reason"]
            ),
        )
        self.decision = decision


def validate_before_execution(candidate: Any, config: Dict[str, Any]) -> Any:
    decision = validate_candidate(candidate, config)
    if not decision["feasible"]:
        raise CandidateRejectedForExecution(decision)
    return candidate


def execute_candidate(
    simulator: Any,
    candidate: Any,
    seed: int,
    config: Dict[str, Any],
) -> Any:
    """Revalidate at the handoff itself, then invoke the injected simulator."""
    validated = validate_before_execution(candidate, config)
    return simulator.run(validated, seed)
