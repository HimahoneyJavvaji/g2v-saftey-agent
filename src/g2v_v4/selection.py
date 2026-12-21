"""Auditable multi-objective selection for feasible G2V-V4 candidates."""
from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Dict, List, Optional, Sequence, Tuple

from src.scenario.schema import CutInScenario

from .diversity import (
    canonical_fingerprint,
    is_near_duplicate,
    normalized_l1,
    novelty_score,
    underrepresented_region_score,
    underrepresented_region_score,
)
from .validation import validate_candidate


@dataclass(frozen=True)
class G2Vv4Selection:
    selected: CutInScenario
    source: str
    score: float
    components: Dict[str, float]
    rejected: List[Dict[str, Any]]
    ranked: List[Dict[str, Any]]

    def as_dict(self) -> Dict[str, Any]:
        result = asdict(self)
        result["selected"] = self.selected.model_dump()
        return result


def _critical_label(record: Dict[str, Any], config: Dict[str, Any]) -> Optional[float]:
    verification = record.get("verification")
    if not isinstance(verification, dict):
        return None
    if not (
        verification.get("valid") is True
        and verification.get("simulation_completed") is True
    ):
        return None
    collision = verification.get("collision") is True
    ttc = verification.get("min_ttc_s")
    try:
        ttc_value = float(ttc)
    except (TypeError, ValueError, OverflowError):
        ttc_value = None
    critical = collision or (
        ttc_value is not None
        and ttc_value >= 0.0
        and ttc_value < float(config["safety"]["critical_ttc_threshold_s"])
    )
    return 1.0 if critical else 0.0


def _critical_potential(
    candidate: CutInScenario,
    history: Sequence[Dict[str, Any]],
    config: Dict[str, Any],
    neighbors: int,
) -> float:
    labeled = []
    for row in history:
        label = _critical_label(row, config)
        parameters = row.get("parameters")
        if label is None or not isinstance(parameters, dict):
            continue
        distance = normalized_l1(candidate, parameters, config)
        labeled.append((distance, label))
    if not labeled:
        return 0.5
    nearest = sorted(labeled, key=lambda pair: pair[0])[:max(1, neighbors)]
    weights = [1.0 / max(distance, 1e-6) for distance, _ in nearest]
    return sum(weight * label for weight, (_, label) in zip(weights, nearest)) / sum(weights)


def _feedback_alignment(
    candidate: CutInScenario,
    previous: Optional[Dict[str, Any]],
    feedback: Optional[Dict[str, Any]],
    config: Dict[str, Any],
) -> float:
    if not previous or not feedback or not feedback.get("recommended_dimension"):
        return 0.5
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
    return max(0.0, min(1.0, aligned / max(float(config["g2v_v4"]["minimum_guided_step_fraction"]), 1e-9)))


def _batch_diversity(candidate: CutInScenario, batch: Sequence[CutInScenario], config: Dict[str, Any]) -> float:
    peers = [item for item in batch if item is not candidate]
    if not peers:
        return 0.5
    return sum(normalized_l1(candidate, item, config) for item in peers) / float(len(peers))


def _score(
    candidate: CutInScenario,
    trace_row: Dict[str, Any],
    batch: Sequence[CutInScenario],
    history: Sequence[Dict[str, Any]],
    previous: Optional[Dict[str, Any]],
    feedback: Optional[Dict[str, Any]],
    config: Dict[str, Any],
) -> Dict[str, float]:
    weights = config["g2v_v4"]["selection_weights"]
    if any(float(weight) < 0.0 for weight in weights.values()) or not abs(
        sum(float(weight) for weight in weights.values()) - 1.0
    ) <= 1e-9:
        raise ValueError("V4 selection weights must be nonnegative and sum to 1.0")
    components = {
        "critical_scenario_potential": _critical_potential(
            candidate, history, config, int(config["g2v_v4"]["critical_neighbors"])
        ),
        "batch_diversity": _batch_diversity(candidate, batch, config),
        "region_coverage": underrepresented_region_score(
            candidate,
            history,
            config,
            bins=int(config["g2v_v4"]["region_bins"]),
        ),
        "novelty": novelty_score(candidate, history, config),
        "feedback_alignment": _feedback_alignment(candidate, previous, feedback, config),
        "generation_reliability": float(trace_row.get("generation_reliability", 1.0)),
    }
    if any(value < 0.0 or value > 1.0 for value in components.values()):
        raise ValueError("Candidate score components must be in [0, 1]")
    components["score"] = sum(
        float(weights[name]) * components[name]
        for name in components
    )
    return components


def select_candidate(
    candidates: Sequence[CutInScenario],
    trace: Sequence[Dict[str, Any]],
    config: Dict[str, Any],
    history: Sequence[Dict[str, Any]],
    previous: Optional[Dict[str, Any]] = None,
    feedback: Optional[Dict[str, Any]] = None,
    source: str = "llm",
) -> G2Vv4Selection:
    """Rank valid novel candidates; never silently fall back to a duplicate."""
    threshold = float(config["g2v_v4"]["near_duplicate_distance"])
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
        except ValueError as error:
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
                "fingerprint": canonical_fingerprint(candidate, config),
            })
            continue
        eligible.append((index, candidate))

    if not eligible:
        raise ValueError(
            "No novel feasible candidate is available; preserve the attempt as failed"
        )

    batch = [candidate for _, candidate in eligible]
    ranked = []
    for index, candidate in eligible:
        trace_row = trace_by_scenario_id.get(candidate.scenario_id, {})
        components = _score(
            candidate,
            trace_row,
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
            "components": components,
        })
    ranked.sort(key=lambda row: (-row["components"]["score"], row["candidate_index"]))
    best = ranked[0]
    chosen = next(candidate for index, candidate in eligible if index == best["candidate_index"])
    return G2Vv4Selection(
        selected=chosen,
        source=source,
        score=float(best["components"]["score"]),
        components=dict(best["components"]),
        rejected=rejected,
        ranked=ranked,
    )
