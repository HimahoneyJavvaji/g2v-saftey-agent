"""Feedback-guided candidate selection with a deterministic bounded fallback."""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

from src.feedback.diagnosis import SafetyDiagnosis
from .mutation import mutate_scenario, mutation_step_fraction
from .schema import CutInScenario
from src.feedback.memory import ScenarioMemory
from src.scenario.feasibility import evaluate_cut_in_feasibility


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
    candidate_count: int = 1
    selected_index: int = 0
    candidate_scores: List[Dict[str, Any]] = field(default_factory=list)

    def as_dict(self) -> Dict[str, Any]:
        payload = asdict(self)
        payload["selected"] = self.selected.model_dump()
        payload["candidate_scores"] = self.candidate_scores or []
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
    """Score guidance against only the preceding valid CARLA verification."""
    empty = {
        "historical_evidence_status": "insufficient",
        "collision_evidence": 0.0,
        "projected_ttc_evidence": 0.0,
        "cut_in_ttc_evidence": 0.0,
        "ttc_evidence": 0.0,
        "distance_evidence": 0.0,
        "closing_speed_evidence": 0.0,
        "guided_movement": 0.0,
        "contributing_field_match": 0.0,
        "safety_relevance": 0.0,
    }
    if not isinstance(verification, dict):
        return empty
    completed = str(verification.get("simulation_completed", False)).strip().lower() in {"true", "1"}
    valid = str(verification.get("valid", False)).strip().lower() in {"true", "1"}
    if not (completed and valid):
        return empty

    safety = config["safety"]
    near_ttc = float(safety["near_critical_ttc_threshold_s"])
    distance_threshold = float(safety["small_distance_threshold_m"])
    closing_threshold = float(safety.get("high_closing_speed_threshold_mps", 5.0))

    def severity(value: Any, threshold: float) -> float:
        try:
            numeric = float(value)
        except (OverflowError, TypeError, ValueError):
            return 0.0
        if not math.isfinite(numeric) or numeric < 0.0 or threshold <= 0.0:
            return 0.0
        return max(0.0, min(1.0, (threshold - numeric) / threshold))

    collision_evidence = (
        1.0
        if verification.get("collision") is True
        or str(verification.get("collision", "")).strip().lower() in {"true", "1"}
        else 0.0
    )
    projected_ttc_evidence = severity(verification.get("min_ttc_s"), near_ttc)
    cut_in_ttc_evidence = severity(
        verification.get("min_cut_in_ttc_s"),
        near_ttc,
    )
    ttc_evidence = max(projected_ttc_evidence, cut_in_ttc_evidence)
    distance_evidence = severity(
        verification.get("min_distance_m"),
        distance_threshold,
    )
    try:
        closing = float(verification.get("max_closing_speed_mps"))
    except (OverflowError, TypeError, ValueError):
        closing = float("nan")
    closing_evidence = (
        max(0.0, min(1.0, closing / closing_threshold))
        if math.isfinite(closing) and closing >= 0.0 and closing_threshold > 0.0
        else 0.0
    )

    measured_evidence = (
        0.30 * collision_evidence
        + 0.35 * ttc_evidence
        + 0.20 * distance_evidence
        + 0.15 * closing_evidence
    )
    field = diagnosis.recommended_mutation_dimension
    contributing = getattr(diagnosis, "contributing_parameters", ())
    contributing_match = 1.0 if field in contributing else 0.25
    bounds = config["scenario"]["bounds"].get(field)
    guided_movement = 0.0
    if bounds is not None and field in candidate.__class__.model_fields:
        low, high = (float(value) for value in bounds)
        old_value = float(getattr(previous, field))
        new_value = float(getattr(candidate, field))
        if high > low:
            normalized_change = (new_value - old_value) / (high - low)
            if diagnosis.mutation_direction == "increase":
                guided_movement = max(0.0, min(1.0, normalized_change))
            elif diagnosis.mutation_direction == "decrease":
                guided_movement = max(0.0, min(1.0, -normalized_change))

    return {
        "historical_evidence_status": (
            "sufficient"
            if any(
                value > 0.0
                for value in (
                    collision_evidence,
                    projected_ttc_evidence,
                    cut_in_ttc_evidence,
                    distance_evidence,
                    closing_evidence,
                )
            )
            else "insufficient"
        ),
        "collision_evidence": collision_evidence,
        "projected_ttc_evidence": projected_ttc_evidence,
        "cut_in_ttc_evidence": cut_in_ttc_evidence,
        "ttc_evidence": ttc_evidence,
        "distance_evidence": distance_evidence,
        "closing_speed_evidence": closing_evidence,
        "guided_movement": guided_movement,
        "contributing_field_match": contributing_match,
        "safety_relevance": max(
            0.0,
            min(1.0, measured_evidence * guided_movement * contributing_match),
        ),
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
    novelty_weight = float(weights.get("novelty", 0.35))
    coverage_weight = float(weights.get("underrepresented", 0.25))
    guidance_weight = float(weights.get("guidance", 0.15))
    safety_weight = float(weights.get("safety_relevance", 0.20))
    validity_weight = float(weights.get("validity", 0.05))

    novelty = memory.novelty_score(candidate.model_dump()) if memory is not None else 1.0
    coverage = memory.underrepresented_region_score(candidate.model_dump()) if memory is not None else 0.5
    valid = _candidate_is_config_valid(candidate, config)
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
        + validity_weight * float(valid)
    )
    return {
        "novelty": novelty,
        "underrepresented": coverage,
        "guidance": float(guidance),
        "validity": float(valid),
        "safety_relevance": safety_relevance,
        "selection_score": score,
        "historical_evidence_status": evidence["historical_evidence_status"],
        "collision_evidence": evidence["collision_evidence"],
        "projected_ttc_evidence": evidence["projected_ttc_evidence"],
        "cut_in_ttc_evidence": evidence["cut_in_ttc_evidence"],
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

    if (
        candidate is not None
        and not candidate_is_duplicate
        and evaluate_cut_in_feasibility(candidate)["feasible"]
        and _candidate_is_config_valid(candidate, config)
        and follows_guidance(candidate, previous, diagnosis)
    ):
        return candidate, False

    mutation_attempts = max(
        1,
        int(
            config.get("improved_proposed", {}).get(
                "candidate_generation_limit",
                3,
            )
        ),
    )
    for _attempt in range(mutation_attempts):
        try:
            mutated = mutate_scenario(previous, diagnosis, config)
        except (ValueError, TypeError):
            mutated = None
        if mutated is not None:
            field = diagnosis.recommended_mutation_dimension
            changed = getattr(mutated, field) != getattr(previous, field)
            if (
                changed
                and _candidate_is_config_valid(mutated, config)
                and evaluate_cut_in_feasibility(mutated)["feasible"]
            ):
                return mutated, True

    bounded = generate_bounded_feedback_candidates(
        previous,
        diagnosis,
        config,
        limit=mutation_attempts,
        seed=sum(ord(character) for character in candidate.scenario_id)
        if candidate is not None
        else 0,
    )
    for mutation_candidate in bounded:
        if (
            evaluate_cut_in_feasibility(mutation_candidate)["feasible"]
            and _candidate_is_config_valid(mutation_candidate, config)
        ):
            return mutation_candidate, True

    if (
        candidate is not None
        and evaluate_cut_in_feasibility(candidate)["feasible"]
        and _candidate_is_config_valid(candidate, config)
    ):
        return candidate, False
    raise ValueError(
        "No G2V candidate or mutation passed the shared joint kinematic "
        "feasibility rule"
    )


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


def _candidate_is_config_valid(
    candidate: CutInScenario,
    config: Dict[str, Any],
) -> bool:
    if not evaluate_cut_in_feasibility(candidate)["feasible"]:
        return False
    for field_name, interval in config["scenario"]["bounds"].items():
        value = float(getattr(candidate, field_name))
        low, high = (float(bound) for bound in interval)
        if not low <= value <= high:
            return False
    scenario_config = config["scenario"]
    return (
        candidate.ego_lane == scenario_config["ego_lane"]
        and candidate.npc_lane == scenario_config["npc_lane"]
        and candidate.traffic_density in scenario_config["traffic_density"]
        and candidate.weather in scenario_config["weather"]
    )


def _candidate_duplicate_flags(
    candidate: CutInScenario,
    memory: Optional[ScenarioMemory],
    config: Dict[str, Any],
    recent_history_size: Optional[int],
) -> Tuple[bool, bool]:
    if memory is None:
        return False, False
    parameters = candidate.model_dump()
    exact = memory.exact_duplicate(parameters, recent_history_size)
    near_distance = float(
        config.get("improved_proposed", {})
        .get("novelty", {})
        .get("near_duplicate_distance", 0.005)
    )
    near = memory.near_duplicate(
        parameters,
        near_distance,
        recent_history_size,
    )
    return exact, near


def generate_bounded_feedback_candidates(
    previous: CutInScenario,
    diagnosis: SafetyDiagnosis,
    config: Dict[str, Any],
    limit: int,
    seed: int = 0,
) -> List[CutInScenario]:
    """Create reproducible target-directed variations across the parameter archive."""
    field_name = diagnosis.recommended_mutation_dimension
    bounds = config["scenario"]["bounds"].get(field_name)
    if (
        limit <= 0
        or bounds is None
        or field_name not in previous.__class__.model_fields
        or diagnosis.mutation_direction not in {"increase", "decrease"}
    ):
        return []
    low, high = (float(value) for value in bounds)
    if high <= low:
        return []

    fields = [
        name
        for name in (
            "ego_speed_kmh",
            "npc_speed_kmh",
            "initial_distance_m",
            "cut_in_time_s",
        )
        if name != field_name
    ]
    if not fields:
        return []
    fraction = mutation_step_fraction(config, diagnosis.safety_class)
    exploration_fraction = float(
        config.get("improved_proposed", {}).get(
            "fallback_exploration_step_fraction",
            0.10,
        )
    )
    direction = 1.0 if diagnosis.mutation_direction == "increase" else -1.0
    multipliers = (1.0, 2.0, 0.5, 1.5, 3.0)
    candidates = []
    seen_parameters = set()
    for index in range(max(limit * len(fields) * 2, limit)):
        data = previous.model_dump()
        old_target = float(data[field_name])
        target_step = (high - low) * fraction * multipliers[index % len(multipliers)]
        data[field_name] = max(low, min(high, old_target + direction * target_step))
        if data[field_name] == old_target:
            continue

        secondary = fields[(int(seed) + index) % len(fields)]
        secondary_low, secondary_high = (
            float(value)
            for value in config["scenario"]["bounds"][secondary]
        )
        secondary_direction = (
            1.0 if (index + int(seed)) % 2 == 0 else -1.0
        )
        current_secondary = float(data[secondary])
        data[secondary] = max(
            secondary_low,
            min(
                secondary_high,
                current_secondary
                + (secondary_high - secondary_low)
                * exploration_fraction
                * secondary_direction,
            ),
        )

        data.pop("scenario_id", None)
        candidate = CutInScenario(**data)
        if not _candidate_is_config_valid(candidate, config):
            continue
        parameters = tuple(
            float(getattr(candidate, name))
            for name in (
                "ego_speed_kmh",
                "npc_speed_kmh",
                "initial_distance_m",
                "cut_in_time_s",
            )
        )
        if parameters in seen_parameters:
            continue
        seen_parameters.add(parameters)
        candidates.append(candidate)
        if len(candidates) >= limit:
            break

    if len(candidates) < limit:
        data_template = previous.model_dump()
        old_target = float(data_template[field_name])
        for fraction_index, fraction in enumerate((0.25, 0.5, 0.75, 1.0)):
            data = dict(data_template)
            target = (
                low + (high - low) * fraction
                if direction > 0
                else high - (high - low) * fraction
            )
            data[field_name] = target
            bounds = config["scenario"]["bounds"]
            initial_low, initial_high = (
                float(value) for value in bounds["initial_distance_m"]
            )
            data["initial_distance_m"] = (
                initial_low
                + (initial_high - initial_low)
                * (0.75 + 0.25 * (fraction_index % 2))
            )
            npc_low, npc_high = (
                float(value) for value in bounds["npc_speed_kmh"]
            )
            data["npc_speed_kmh"] = (
                npc_high
                if float(data["ego_speed_kmh"]) > npc_low
                else npc_high
            )
            cut_low, cut_high = (
                float(value) for value in bounds["cut_in_time_s"]
            )
            data["cut_in_time_s"] = cut_low + (
                cut_high - cut_low
            ) * (0.25 if fraction_index % 2 == 0 else 0.5)
            data.pop("scenario_id", None)
            try:
                candidate = CutInScenario(**data)
            except (TypeError, ValueError):
                continue
            if not _candidate_is_config_valid(candidate, config):
                continue
            parameters = tuple(
                float(getattr(candidate, name))
                for name in (
                    "ego_speed_kmh",
                    "npc_speed_kmh",
                    "initial_distance_m",
                    "cut_in_time_s",
                )
            )
            if parameters in seen_parameters:
                continue
            seen_parameters.add(parameters)
            candidates.append(candidate)
            if len(candidates) >= limit:
                break
    return candidates


def _score_candidate_batch(
    candidates: Sequence[CutInScenario],
    source: str,
    previous: CutInScenario,
    diagnosis: SafetyDiagnosis,
    config: Dict[str, Any],
    memory: Optional[ScenarioMemory],
    recent_history_size: Optional[int],
    verification: Optional[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    scores = []
    for index, candidate in enumerate(candidates):
        components = candidate_selection_score(
            candidate,
            previous,
            diagnosis,
            memory,
            config,
            verification,
        )
        exact, near = _candidate_duplicate_flags(
            candidate,
            memory,
            config,
            recent_history_size,
        )
        scores.append(
            {
                "candidate_index": index,
                "source": source,
                "scenario": candidate.model_dump(),
                "exact_duplicate": exact,
                "near_duplicate": near,
                "eligible": (
                    bool(components["validity"])
                    and not exact
                    and not near
                    and bool(components["guidance"])
                ),
                **components,
            }
        )
    return scores


def select_feedback_candidate_batch(
    candidates: Sequence[CutInScenario],
    previous: CutInScenario,
    diagnosis: SafetyDiagnosis,
    config: Dict[str, Any],
    memory: Optional[ScenarioMemory] = None,
    recent_history_size: Optional[int] = None,
    verification: Optional[Dict[str, Any]] = None,
    seed: int = 0,
) -> CandidateSelectionDecision:
    """Rank valid LLM proposals and diverse bounded fallbacks against the archive."""
    llm_candidates = [
        candidate
        for candidate in candidates
        if evaluate_cut_in_feasibility(candidate)["feasible"]
        and _candidate_is_config_valid(candidate, config)
    ]
    scored = _score_candidate_batch(
        llm_candidates,
        "llm",
        previous,
        diagnosis,
        config,
        memory,
        recent_history_size,
        verification,
    )
    eligible = [row for row in scored if row["eligible"]]
    fallback_candidates: List[CutInScenario] = []
    fallback_scores: List[Dict[str, Any]] = []
    if not eligible:
        fallback_limit = int(
            config.get("improved_proposed", {}).get(
                "candidate_generation_limit",
                max(1, len(llm_candidates)),
            )
        )
        fallback_candidates = generate_bounded_feedback_candidates(
            previous,
            diagnosis,
            config,
            fallback_limit,
            seed,
        )
        fallback_scores = _score_candidate_batch(
            fallback_candidates,
            "bounded_fallback",
            previous,
            diagnosis,
            config,
            memory,
            recent_history_size,
            verification,
        )
        scored.extend(fallback_scores)
        eligible = [row for row in fallback_scores if row["eligible"]]

    if eligible:
        selected_score = max(
            eligible,
            key=lambda row: (
                float(row["selection_score"]),
                -int(row["candidate_index"]),
            ),
        )
        selected_source = selected_score["source"]
        selected_index = int(selected_score["candidate_index"])
        selected = (
            llm_candidates[selected_index]
            if selected_source == "llm"
            else fallback_candidates[selected_index]
        )
        fallback_used = selected_source == "bounded_fallback"
        reason = (
            "ranked_novel_guidance_compliant_llm_candidate"
            if not fallback_used
            else "ranked_archive_novel_bounded_fallback"
        )
    else:
        valid_rows = [row for row in scored if row["validity"]]
        nonduplicate_rows = [
            row
            for row in valid_rows
            if not row["exact_duplicate"] and not row["near_duplicate"]
        ]
        selection_pool = nonduplicate_rows or valid_rows
        if not selection_pool:
            raise ValueError("No valid LLM or bounded fallback candidate is available")
        selected_score = max(
            selection_pool,
            key=lambda row: (
                float(row["selection_score"]),
                -int(row["candidate_index"]),
            ),
        )
        selected_source = selected_score["source"]
        selected_index = int(selected_score["candidate_index"])
        selected = (
            llm_candidates[selected_index]
            if selected_source == "llm"
            else fallback_candidates[selected_index]
        )
        fallback_used = selected_source == "bounded_fallback"
        reason = "no_guidance_compliant_novel_candidate_available"

    selected_table_index = next(
        index for index, row in enumerate(scored) if row is selected_score
    )
    return CandidateSelectionDecision(
        selected=selected,
        fallback_used=fallback_used,
        exact_duplicate=bool(selected_score["exact_duplicate"]),
        near_duplicate=bool(selected_score["near_duplicate"]),
        novelty_score=float(selected_score["novelty"]),
        underrepresented_score=float(selected_score["underrepresented"]),
        guidance_adherent=follows_guidance(selected, previous, diagnosis),
        selection_score=float(selected_score["selection_score"]),
        reason=reason,
        historical_evidence_status=str(selected_score["historical_evidence_status"]),
        collision_evidence=float(selected_score["collision_evidence"]),
        ttc_evidence=float(selected_score["ttc_evidence"]),
        distance_evidence=float(selected_score["distance_evidence"]),
        closing_speed_evidence=float(selected_score["closing_speed_evidence"]),
        guided_movement=float(selected_score["guided_movement"]),
        contributing_field_match=float(selected_score["contributing_field_match"]),
        safety_relevance=float(selected_score["safety_relevance"]),
        candidate_count=len(scored),
        selected_index=selected_table_index,
        candidate_scores=scored,
    )


def select_initial_candidate_batch(
    candidates: Sequence[CutInScenario],
    config: Dict[str, Any],
    memory: Optional[ScenarioMemory] = None,
    recent_history_size: Optional[int] = None,
) -> CandidateSelectionDecision:
    """Choose the first G2V scenario by archive novelty without invented feedback."""
    candidates = [
        candidate
        for candidate in candidates
        if evaluate_cut_in_feasibility(candidate)["feasible"]
        and _candidate_is_config_valid(candidate, config)
    ]
    if not candidates:
        raise ValueError(
            "No valid initial G2V candidate passed the shared joint "
            "kinematic feasibility rule"
        )
    settings = config.get("improved_proposed", {})
    weights = settings.get("selection_weights", {})
    novelty_weight = float(weights.get("novelty", 0.35))
    coverage_weight = float(weights.get("underrepresented", 0.25))
    validity_weight = float(weights.get("validity", 0.05))
    scores = []
    candidates = list(candidates)
    for index, candidate in enumerate(candidates):
        parameters = candidate.model_dump()
        novelty = memory.novelty_score(parameters) if memory is not None else 1.0
        coverage = (
            memory.underrepresented_region_score(parameters)
            if memory is not None
            else 0.5
        )
        valid = _candidate_is_config_valid(candidate, config)
        exact, near = _candidate_duplicate_flags(
            candidate,
            memory,
            config,
            recent_history_size,
        )
        scores.append(
            {
                "candidate_index": index,
                "source": "llm",
                "scenario": parameters,
                "exact_duplicate": exact,
                "near_duplicate": near,
                "eligible": valid and not exact and not near,
                "novelty": novelty,
                "underrepresented": coverage,
                "guidance": 0.0,
                "validity": float(valid),
                "safety_relevance": 0.0,
                "selection_score": (
                    novelty_weight * novelty
                    + coverage_weight * coverage
                    + validity_weight * float(valid)
                ),
                "historical_evidence_status": "no_previous_verification",
                "collision_evidence": 0.0,
                "projected_ttc_evidence": 0.0,
                "cut_in_ttc_evidence": 0.0,
                "ttc_evidence": 0.0,
                "distance_evidence": 0.0,
                "closing_speed_evidence": 0.0,
                "guided_movement": 0.0,
                "contributing_field_match": 0.0,
            }
        )
    eligible = [row for row in scores if row["eligible"]]
    selection_pool = eligible or [row for row in scores if row["validity"]]
    if not selection_pool:
        raise ValueError("No valid initial G2V candidate is available")
    selected_score = max(
        selection_pool,
        key=lambda row: (
            float(row["selection_score"]),
            -int(row["candidate_index"]),
        ),
    )
    selected_index = int(selected_score["candidate_index"])
    return CandidateSelectionDecision(
        selected=candidates[selected_index],
        fallback_used=False,
        exact_duplicate=bool(selected_score["exact_duplicate"]),
        near_duplicate=bool(selected_score["near_duplicate"]),
        novelty_score=float(selected_score["novelty"]),
        underrepresented_score=float(selected_score["underrepresented"]),
        guidance_adherent=False,
        selection_score=float(selected_score["selection_score"]),
        reason=(
            "ranked_initial_candidate_by_archive_novelty"
            if eligible
            else "no_novel_initial_candidate_available"
        ),
        historical_evidence_status="no_previous_verification",
        candidate_count=len(scores),
        selected_index=selected_index,
        candidate_scores=scores,
    )
