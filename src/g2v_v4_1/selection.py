"""Deterministic multi-objective selection with evidence-aware criticality."""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from typing import Any, Dict, List, Optional, Sequence, Tuple

from src.scenario.schema import CutInScenario

from .constants import (
    CRITICAL_TTC_THRESHOLD_S,
    NEUTRAL_COMPONENT_SCORE,
    REGION_COVERAGE_VERSION,
    SELECTION_WEIGHTS,
)
from .diversity import (
    is_near_duplicate,
    normalized_l1,
    novelty_score,
    region_coverage_score,
)
from .validation import validate_candidate


def _maneuver_completed(record: Dict[str, Any]) -> Optional[bool]:
    feedback = record.get("structured_feedback")
    if isinstance(feedback, dict) and "maneuver_completed" in feedback:
        value = feedback["maneuver_completed"]
        return value if isinstance(value, bool) else None
    verification = record.get("verification")
    if not isinstance(verification, dict):
        return None
    if verification.get("cut_in_completed") is True:
        return True
    status = str(verification.get("maneuver_status") or "").lower()
    if status in {"completed", "reached_target", "success", "succeeded"}:
        return True
    if verification.get("cut_in_completed") is False or status in {
        "failed", "incomplete", "in_progress", "not_started"
    }:
        return False
    return None


def _finite_ttc(verification: Dict[str, Any]) -> Optional[float]:
    value = verification.get("min_ttc_s")
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    if not math.isfinite(number) or number < 0.0:
        return None
    return number


def _critical_label(record: Dict[str, Any], config: Dict[str, Any]) -> Optional[float]:
    verification = record.get("verification")
    if not isinstance(verification, dict):
        return None
    collision = verification.get("collision")
    ttc = _finite_ttc(verification)
    critical_threshold = float(
        config["safety"]["critical_ttc_threshold_s"]
    )

    # A directly measured critical event is positive even when maneuver completion failed.
    if collision is True or (ttc is not None and ttc < critical_threshold):
        return 1.0

    completed = verification.get("simulation_completed") is True
    valid = verification.get("valid") is True
    maneuver_completed = _maneuver_completed(record)
    # A noncritical result is negative only when the intended maneuver was measured.
    if (
        valid
        and completed
        and maneuver_completed is True
        and collision is False
        and ttc is not None
        and ttc >= critical_threshold
    ):
        return 0.0
    return None


def _critical_potential(
    candidate: CutInScenario,
    history: Sequence[Dict[str, Any]],
    config: Dict[str, Any],
    neighbors: int,
) -> Tuple[float, Dict[str, int]]:
    labeled = []
    positive_count = 0
    negative_count = 0
    for row in history:
        label = _critical_label(row, config)
        parameters = row.get("parameters")
        if label is None or not isinstance(parameters, dict):
            continue
        try:
            distance = normalized_l1(candidate, parameters, config)
        except (TypeError, ValueError, OverflowError):
            continue
        labeled.append((distance, label))
        if label == 1.0:
            positive_count += 1
        else:
            negative_count += 1
    evidence = {
        "positive_count": positive_count,
        "negative_count": negative_count,
        "effective_labeled_sample_count": positive_count + negative_count,
    }
    if not labeled or positive_count == 0 or negative_count == 0:
        return NEUTRAL_COMPONENT_SCORE, evidence
    nearest = sorted(labeled, key=lambda pair: pair[0])[:max(1, neighbors)]
    weights = [1.0 / max(distance, 1e-6) for distance, _ in nearest]
    value = sum(weight * label for weight, (_, label) in zip(weights, nearest))
    return value / sum(weights), evidence


def _feedback_alignment(
    candidate: CutInScenario,
    previous: Optional[Dict[str, Any]],
    feedback: Optional[Dict[str, Any]],
    config: Dict[str, Any],
) -> float:
    if not previous or not feedback or not feedback.get("recommended_dimension"):
        return NEUTRAL_COMPONENT_SCORE
    field = feedback["recommended_dimension"]
    direction = feedback.get("recommended_direction")
    if field not in CutInScenario.model_fields:
        return 0.0
    old = float(previous[field])
    new = float(getattr(candidate, field))
    low, high = (float(value) for value in config["scenario"]["bounds"][field])
    if high <= low:
        return 0.0
    signed_move = (new - old) / (high - low)
    aligned = signed_move if direction == "increase" else -signed_move
    minimum_step = float(config["g2v_v4_1"]["minimum_guided_step_fraction"])
    return max(0.0, min(1.0, aligned / max(minimum_step, 1e-9)))


def _batch_diversity(
    candidate: CutInScenario,
    batch: Sequence[CutInScenario],
    config: Dict[str, Any],
) -> float:
    peers = [item for item in batch if item is not candidate]
    if not peers:
        return NEUTRAL_COMPONENT_SCORE
    return sum(normalized_l1(candidate, item, config) for item in peers) / float(len(peers))


def score_candidate(
    candidate: CutInScenario,
    trace_row: Dict[str, Any],
    batch: Sequence[CutInScenario],
    history: Sequence[Dict[str, Any]],
    previous: Optional[Dict[str, Any]],
    feedback: Optional[Dict[str, Any]],
    config: Dict[str, Any],
) -> Dict[str, Any]:
    weights = config["g2v_v4_1"]["selection_weights"]
    if weights != SELECTION_WEIGHTS:
        raise ValueError("V4.1 selection weights differ from their frozen values")
    criticality, evidence = _critical_potential(
        candidate,
        history,
        config,
        int(config["g2v_v4_1"]["critical_neighbors"]),
    )
    region = region_coverage_score(candidate, history, config)
    components = {
        "critical_scenario_potential": criticality,
        "batch_diversity": _batch_diversity(candidate, batch, config),
        "region_coverage": region["score"],
        "novelty": novelty_score(candidate, history, config),
        "feedback_alignment": _feedback_alignment(
            candidate, previous, feedback, config
        ),
        "generation_reliability": float(trace_row.get("generation_reliability", 1.0)),
    }
    if any(value < 0.0 or value > 1.0 for value in components.values()):
        raise ValueError("Candidate score components must be in [0, 1]")
    score = sum(float(weights[name]) * components[name] for name in weights)
    return {
        "score": score,
        "components": components,
        "critical_potential_evidence": evidence,
        "region_coverage_version": region["version"],
        "region_coverage_discriminative": region["discriminative"],
        "region_coverage_note": region["reason"],
    }


@dataclass(frozen=True)
class G2Vv41Selection:
    selected: CutInScenario
    source: str
    score: float
    components: Dict[str, float]
    critical_potential_evidence: Dict[str, int]
    rejected: List[Dict[str, Any]]
    ranked: List[Dict[str, Any]]

    def as_dict(self) -> Dict[str, Any]:
        result = asdict(self)
        result["selected"] = self.selected.model_dump()
        return result


def select_candidate(
    candidates: Sequence[CutInScenario],
    trace: Sequence[Dict[str, Any]],
    config: Dict[str, Any],
    history: Sequence[Dict[str, Any]],
    previous: Optional[Dict[str, Any]] = None,
    feedback: Optional[Dict[str, Any]] = None,
    source: str = "llm",
) -> G2Vv41Selection:
    threshold = float(config["g2v_v4_1"]["near_duplicate_distance"])
    trace_by_scenario_id = {
        row["scenario"]["scenario_id"]: row
        for row in trace
        if row.get("status") == "accepted_feasible"
        and isinstance(row.get("scenario"), dict)
        and row["scenario"].get("scenario_id")
    }
    eligible = []
    rejected = []
    for index, candidate in enumerate(candidates):
        decision = validate_candidate(candidate, config)
        if not decision["feasible"]:
            rejected.append({
                "candidate_index": index,
                "status": "rejected_infeasible_at_selection",
                "reason": decision["rejection_reason"],
                "predicted_gap_at_cut_in_m": decision["predicted_gap_at_cut_in_m"],
            })
            continue
        try:
            duplicate = is_near_duplicate(candidate, history, config, threshold)
        except (TypeError, ValueError, OverflowError) as error:
            rejected.append({
                "candidate_index": index,
                "status": "rejected_invalid_parameters",
                "reason": str(error),
            })
            continue
        if duplicate:
            rejected.append({
                "candidate_index": index,
                "status": "rejected_duplicate",
            })
            continue
        eligible.append((index, candidate))

    if not eligible:
        raise ValueError("No novel feasible V4.1 candidate is available")

    batch = [candidate for _, candidate in eligible]
    ranked = []
    for index, candidate in eligible:
        row = trace_by_scenario_id.get(candidate.scenario_id, {})
        calculation = score_candidate(
            candidate,
            row,
            batch,
            history,
            previous,
            feedback,
            config,
        )
        ranked.append({
            "candidate_index": index,
            "scenario": candidate.model_dump(),
            "source": source,
            "score": calculation["score"],
            "components": calculation["components"],
            "critical_potential_evidence": calculation[
                "critical_potential_evidence"
            ],
            "region_coverage_version": REGION_COVERAGE_VERSION,
            "region_coverage_discriminative": False,
            "region_coverage_note": calculation["region_coverage_note"],
        })
    ranked.sort(
        key=lambda row: (
            -row["score"],
            row["candidate_index"],
            row["scenario"]["scenario_id"],
        )
    )
    best = ranked[0]
    chosen = next(
        candidate for index, candidate in eligible
        if index == best["candidate_index"]
    )
    final_decision = validate_candidate(chosen, config)
    if not final_decision["feasible"]:
        raise ValueError(
            "Selected V4.1 candidate failed final selection gate: {}".format(
                final_decision["rejection_reason"]
            )
        )
    return G2Vv41Selection(
        selected=chosen,
        source=source,
        score=float(best["score"]),
        components=dict(best["components"]),
        critical_potential_evidence=dict(best["critical_potential_evidence"]),
        rejected=rejected,
        ranked=ranked,
    )
