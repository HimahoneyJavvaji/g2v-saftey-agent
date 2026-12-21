"""Feedback-guided candidate selection with a deterministic bounded fallback."""
from __future__ import annotations

from typing import Any, Dict, Optional, Tuple
from dataclasses import asdict, dataclass

from src.feedback.diagnosis import SafetyDiagnosis
from .mutation import mutate_scenario
from .schema import CutInScenario
from src.feedback.memory import ScenarioMemory


@dataclass(frozen=True)
class CandidateSelectionDecision:
    selected: CutInScenario
    fallback_used: bool
    exact_duplicate: bool
    near_duplicate: bool
    novelty_score: float
    underrepresented_score: float
    guidance_adherent: bool
    selection_score: float
    reason: str
    historical_evidence_status: str = "insufficient"
    collision_evidence: float = 0.0
    ttc_evidence: float = 0.0
    distance_evidence: float = 0.0
    closing_speed_evidence: float = 0.0
    guided_movement: float = 0.0
    contributing_field_match: float = 0.0
    safety_relevance: float = 0.0

    def as_dict(self) -> Dict[str, Any]:
        payload = asdict(self)
        payload["selected"] = self.selected.model_dump()
        return payload


def follows_guidance(
    candidate: CutInScenario, previous: CutInScenario, diagnosis: SafetyDiagnosis
) -> bool:
    """Return True when the candidate moves the diagnosed field as requested."""
    field = diagnosis.recommended_mutation_dimension
    if field not in candidate.__class__.model_fields:
        return False
    new_value = getattr(candidate, field)
    old_value = getattr(previous, field)
    if diagnosis.mutation_direction == "increase":
        return new_value > old_value
    if diagnosis.mutation_direction == "decrease":
        return new_value < old_value
    return False


def evidence_based_safety_relevance(
        candidate: CutInScenario,
        previous: CutInScenario,
        diagnosis: SafetyDiagnosis,
        verification: Optional[Dict[str, Any]],
        config: Dict[str, Any],
) -> Dict[str, Any]:
        """Score candidate feedback relevance using only prior completed verification evidence."""
        if not isinstance(verification, dict):
            return {
                "historical_evidence_status": "insufficient",
                "collision_evidence": 0.0,
                "ttc_evidence": 0.0,
                "distance_evidence": 0.0,
                "closing_speed_evidence": 0.0,
                "guided_movement": 0.0,
                "contributing_field_match": 0.0,
                "safety_relevance": 0.0,
            }

        completed = str(verification.get("simulation_completed", False)).strip().lower() in {"true", "1"}
        valid = str(verification.get("valid", False)).strip().lower() in {"true", "1"}
        if not (completed and valid):
            return {
                "historical_evidence_status": "insufficient",
                "collision_evidence": 0.0,
                "ttc_evidence": 0.0,
                "distance_evidence": 0.0,
                "closing_speed_evidence": 0.0,
                "guided_movement": 0.0,
                "contributing_field_match": 0.0,
                "safety_relevance": 0.0,
            }

        safety = config["safety"]
        collision_evidence = 1.0 if verification.get("collision") is True or str(verification.get("collision", "")).strip().lower() in {"true", "1"} else 0.0

        ttc_evidence = 0.0
        if verification.get("min_ttc_s") is not None:
            try:
                ttc = float(verification["min_ttc_s"])
                if ttc == ttc:
                    near = float(safety["near_critical_ttc_threshold_s"])
                    ttc_evidence = max(0.0, min(1.0, (near - ttc) / near)) if near > 0 else 0.0
            except (TypeError, ValueError):
                ttc_evidence = 0.0

        distance_evidence = 0.0
        if verification.get("min_distance_m") is not None:
            try:
                distance = float(verification["min_distance_m"])
                if distance == distance:
                    threshold = float(safety["small_distance_threshold_m"])
                    distance_evidence = max(0.0, min(1.0, (threshold - distance) / threshold)) if threshold > 0 else 0.0
            except (TypeError, ValueError):
                distance_evidence = 0.0

        closing_evidence = 0.0
        if verification.get("max_closing_speed_mps") is not None:
            try:
                closing = float(verification["max_closing_speed_mps"])
                if closing == closing:
                    threshold = float(safety.get("high_closing_speed_threshold_mps", 5.0))
                    closing_evidence = max(0.0, min(1.0, closing / threshold)) if threshold > 0 else 0.0
            except (TypeError, ValueError):
                closing_evidence = 0.0

        measured_evidence = (
            0.35 * collision_evidence
            + 0.35 * ttc_evidence
            + 0.20 * distance_evidence
            + 0.10 * closing_evidence
        )

        field = diagnosis.recommended_mutation_dimension
        contributing = getattr(diagnosis, "contributing_parameters", ())
        contributing_match = 1.0 if field in contributing else 0.25
        bounds = config["scenario"]["bounds"].get(field)
        guided_movement = 0.0
        if bounds is not None and field in candidate.__class__.model_fields:
            low = float(bounds[0])
            high = float(bounds[1])
            old_value = float(getattr(previous, field))
            new_value = float(getattr(candidate, field))
            if high > low:
                normalized_change = (new_value - old_value) / (high - low)
                if diagnosis.mutation_direction == "increase":
                    guided_movement = max(0.0, min(1.0, normalized_change))
                elif diagnosis.mutation_direction == "decrease":
                    guided_movement = max(0.0, min(1.0, -normalized_change))

        status = "sufficient" if (
            measured_evidence > 0.0
            or collision_evidence > 0.0
            or ttc_evidence > 0.0
            or distance_evidence > 0.0
            or closing_evidence > 0.0
        ) else "insufficient"

        safety_relevance = measured_evidence * guided_movement * contributing_match
        return {
            "historical_evidence_status": status,
            "collision_evidence": collision_evidence,
            "ttc_evidence": ttc_evidence,
            "distance_evidence": distance_evidence,
            "closing_speed_evidence": closing_evidence,
            "guided_movement": guided_movement,
            "contributing_field_match": contributing_match,
            "safety_relevance": max(0.0, min(1.0, safety_relevance)),
        }
def candidate_selection_score(
    candidate: CutInScenario,
    previous: CutInScenario,
    diagnosis: SafetyDiagnosis,
    memory: Optional[ScenarioMemory],
    config: Dict[str, Any],
    verification: Optional[Dict[str, Any]] = None,
) -> Dict[str, float]:
    """Balance guidance, novelty, region coverage, and prior measured risk evidence."""
    guidance = follows_guidance(candidate, previous, diagnosis)
    settings = config.get("improved_proposed", {})
    weights = settings.get("selection_weights", {})
    novelty_weight = float(weights.get("novelty", 0.45))
    coverage_weight = float(weights.get("underrepresented", 0.25))
    guidance_weight = float(weights.get("guidance", 0.20))
    safety_weight = float(weights.get("safety_relevance", 0.10))

    novelty = memory.novelty_score(candidate.model_dump()) if memory is not None else 1.0
    coverage = memory.underrepresented_region_score(candidate.model_dump()) if memory is not None else 0.5
    field = diagnosis.recommended_mutation_dimension
    evidence = evidence_based_safety_relevance(
        candidate,
        previous,
        diagnosis,
        verification,
        config,
    )
    safety_relevance = evidence["safety_relevance"]

    score = (
        novelty_weight * novelty
        + coverage_weight * coverage
        + guidance_weight * float(guidance)
        + safety_weight * safety_relevance
    )
    return {
        "novelty": novelty,
        "underrepresented": coverage,
        "guidance": float(guidance),
        "safety_relevance": safety_relevance,
        "selection_score": score,
        "historical_evidence_status": evidence["historical_evidence_status"],
        "collision_evidence": evidence["collision_evidence"],
        "ttc_evidence": evidence["ttc_evidence"],
        "distance_evidence": evidence["distance_evidence"],
        "closing_speed_evidence": evidence["closing_speed_evidence"],
        "guided_movement": evidence["guided_movement"],
        "contributing_field_match": evidence["contributing_field_match"],
    }


def choose_feedback_candidate(
    candidate: Optional[CutInScenario],
    previous: CutInScenario,
    diagnosis: SafetyDiagnosis,
    config: Dict[str, Any],
    candidate_is_duplicate: bool,
    memory: Optional[ScenarioMemory] = None,
    recent_history_size: Optional[int] = None,
) -> Tuple[CutInScenario, bool]:
    """Keep a valid, novel, feedback-compliant LLM candidate; otherwise mutate.

    Returns (selected scenario, fallback_used). The fallback is deterministic,
    bounded by the scenario schema, and based only on prior measured diagnosis.
    It does not claim the selected candidate is safer until CARLA verifies it.
    """
    novelty_settings = config.get("improved_proposed", {}).get("novelty", {})
    near_distance = float(novelty_settings.get("near_duplicate_distance", 0.005))
    recent = recent_history_size
    exact_duplicate = bool(
        candidate is not None
        and memory is not None
        and memory.exact_duplicate(candidate.model_dump(), recent)
    )
    near_duplicate = bool(
        candidate is not None
        and memory is not None
        and memory.near_duplicate(candidate.model_dump(), near_distance, recent)
    )
    candidate_is_duplicate = candidate_is_duplicate or exact_duplicate or near_duplicate

    if candidate is not None and not candidate_is_duplicate and follows_guidance(candidate, previous, diagnosis):
        return candidate, False

    try:
        mutated = mutate_scenario(previous, diagnosis, config)
    except (ValueError, TypeError):
        if candidate is not None:
            return candidate, False
        raise

    field = diagnosis.recommended_mutation_dimension
    changed = getattr(mutated, field) != getattr(previous, field)
    if changed:
        return mutated, True
    if candidate is not None:
        # At a hard parameter bound, a deterministic step may be impossible.
        # Retain the valid LLM candidate and leave its measured outcome visible.
        return candidate, False
    raise ValueError(f"Cannot mutate {field} further in the requested direction")


def select_feedback_candidate(
    candidate: Optional[CutInScenario],
    previous: CutInScenario,
    diagnosis: SafetyDiagnosis,
    config: Dict[str, Any],
    memory: Optional[ScenarioMemory] = None,
    recent_history_size: Optional[int] = None,
    verification: Optional[Dict[str, Any]] = None,
) -> CandidateSelectionDecision:
    """Return both the selected scenario and a durable, auditable decision record."""
    exact_duplicate = bool(
        candidate is not None
        and memory is not None
        and memory.exact_duplicate(candidate.model_dump(), recent_history_size)
    )
    near_duplicate = bool(
        candidate is not None
        and memory is not None
        and memory.near_duplicate(
            candidate.model_dump(),
            float(config.get("improved_proposed", {}).get("novelty", {}).get("near_duplicate_distance", 0.005)),
            recent_history_size,
        )
    )
    scores = candidate_selection_score(candidate, previous, diagnosis, memory, config, verification) if candidate is not None else {
        "novelty": 0.0,
        "underrepresented": 0.0,
        "guidance": 0.0,
        "safety_relevance": 0.0,
        "selection_score": 0.0,
        "historical_evidence_status": "insufficient",
        "collision_evidence": 0.0,
        "ttc_evidence": 0.0,
        "distance_evidence": 0.0,
        "closing_speed_evidence": 0.0,
        "guided_movement": 0.0,
        "contributing_field_match": 0.0,
    }
    selected, fallback_used = choose_feedback_candidate(
        candidate,
        previous,
        diagnosis,
        config,
        exact_duplicate or near_duplicate,
        memory,
        recent_history_size,
    )
    guidance_adherent = follows_guidance(selected, previous, diagnosis)
    reason = (
        "accepted_novel_guidance_compliant_llm_candidate"
        if candidate is selected and not fallback_used
        else "bounded_mutation_fallback"
        if fallback_used
        else "valid_candidate_retained_at_parameter_bound"
    )
    return CandidateSelectionDecision(
        selected=selected,
        fallback_used=fallback_used,
        exact_duplicate=exact_duplicate,
        near_duplicate=near_duplicate,
        novelty_score=float(scores["novelty"]),
        underrepresented_score=float(scores["underrepresented"]),
        guidance_adherent=guidance_adherent,
        selection_score=float(scores["selection_score"]),
        reason=reason,
        historical_evidence_status=str(scores["historical_evidence_status"]),
        collision_evidence=float(scores["collision_evidence"]),
        ttc_evidence=float(scores["ttc_evidence"]),
        distance_evidence=float(scores["distance_evidence"]),
        closing_speed_evidence=float(scores["closing_speed_evidence"]),
        guided_movement=float(scores["guided_movement"]),
        contributing_field_match=float(scores["contributing_field_match"]),
        safety_relevance=float(scores["safety_relevance"]),
    )
