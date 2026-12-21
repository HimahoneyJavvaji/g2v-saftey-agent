"""Typed, non-imputing conversion of verifier records to G2V-V4 guidance."""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from typing import Any, Dict, Optional


def _finite(value: Any) -> Optional[float]:
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (OverflowError, TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _boolean(value: Any) -> bool:
    return value is True or str(value).strip().lower() in {"true", "1"}


@dataclass(frozen=True)
class StructuredFeedback:
    outcome: str
    valid: bool
    simulation_completed: bool
    collision: Optional[bool]
    min_ttc_s: Optional[float]
    ttc_status: str
    ttc_reason: str
    min_distance_m: Optional[float]
    closing_speed_mps: Optional[float]
    safety_verification_pass: Optional[bool]
    failure_reason: Optional[str]
    scenario_parameters: Dict[str, Any]
    adaptation_intent: str
    recommended_dimension: Optional[str]
    recommended_direction: Optional[str]
    rationale: str

    def as_dict(self) -> Dict[str, Any]:
        return asdict(self)


def build_feedback(
    verification: Dict[str, Any],
    scenario: Dict[str, Any],
    safety_config: Dict[str, Any],
    failure_reason: Optional[str] = None,
) -> StructuredFeedback:
    completed = _boolean(verification.get("simulation_completed"))
    valid = _boolean(verification.get("valid"))
    collision = _boolean(verification.get("collision")) if "collision" in verification else None
    ttc = _finite(verification.get("min_ttc_s"))
    if ttc is not None and ttc < 0.0:
        ttc = None
        ttc_status = "invalid_measurement"
        ttc_reason = "negative_min_ttc_s"
    distance = _finite(verification.get("min_distance_m"))
    closing = _finite(
        verification.get("max_closing_speed_mps", verification.get("closing_speed_mps"))
    )
    ttc_status = str(verification.get("ttc_status") or "insufficient_evidence")
    ttc_reason = str(verification.get("ttc_reason") or "no_ttc_status_recorded")
    resolved_failure_reason = (
        failure_reason
        or verification.get("failure_reason")
        or verification.get("maneuver_failure_reason")
    )
    if not valid and resolved_failure_reason is None:
        resolved_failure_reason = (
            verification.get("primary_issue")
            or verification.get("ttc_reason")
            or "verifier_marked_scenario_invalid"
        )
    elif not completed and resolved_failure_reason is None:
        resolved_failure_reason = "simulation_did_not_complete"
    parameters = {
        key: scenario.get(key)
        for key in (
            "ego_speed_kmh",
            "npc_speed_kmh",
            "initial_distance_m",
            "cut_in_time_s",
            "simulation_duration_s",
        )
    }

    if not completed or not valid:
        outcome = "invalid"
        intent = "novelty_only"
        dimension = None
        direction = None
        rationale = "Execution was invalid or incomplete; its safety measurements are not used as evidence."
        pass_value = None
    elif collision:
        outcome = "collision"
        intent = "deescalate_after_collision"
        dimension = "initial_distance_m"
        direction = "increase"
        rationale = "A collision was observed; increase separation to explore the boundary without treating this run as safe."
        pass_value = False
    elif ttc is not None and ttc < float(safety_config["critical_ttc_threshold_s"]):
        outcome = "critical_ttc"
        intent = "explore_critical_boundary"
        dimension = "initial_distance_m"
        direction = "increase"
        rationale = "Finite projected TTC is below the frozen critical threshold without a recorded collision; make a bounded boundary-probing change."
        pass_value = False
    elif (
        (ttc is not None and ttc < float(safety_config["near_critical_ttc_threshold_s"]))
        or (distance is not None and distance < float(safety_config["small_distance_threshold_m"]))
    ):
        outcome = "near_critical"
        intent = "refine_near_boundary"
        dimension = "cut_in_time_s"
        direction = "increase"
        rationale = "Measured TTC or distance is near the frozen boundary; make a bounded orthogonal exploration step."
        pass_value = True
    elif ttc is not None:
        outcome = "too_safe"
        intent = "increase_interaction_bounded"
        dimension = "initial_distance_m"
        direction = "decrease"
        rationale = "Finite TTC is outside the frozen near-critical range with no collision; modestly increase interaction while retaining the hard feasibility gate."
        pass_value = True
    else:
        outcome = "unknown_ttc"
        intent = "novelty_only"
        dimension = None
        direction = None
        rationale = "Projected TTC is unavailable; missing TTC is not interpreted as zero or as evidence of safety."
        pass_value = None

    return StructuredFeedback(
        outcome=outcome,
        valid=valid,
        simulation_completed=completed,
        collision=collision,
        min_ttc_s=ttc,
        ttc_status=ttc_status,
        ttc_reason=ttc_reason,
        min_distance_m=distance,
        closing_speed_mps=closing,
        safety_verification_pass=pass_value,
        failure_reason=resolved_failure_reason,
        scenario_parameters=parameters,
        adaptation_intent=intent,
        recommended_dimension=dimension,
        recommended_direction=direction,
        rationale=rationale,
    )
