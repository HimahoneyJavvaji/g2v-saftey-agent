import copy

import pytest

from src.config_loader import load_config
from src.g2v_v4.adaptation import bounded_adaptations
from src.g2v_v4.diversity import (
    canonical_fingerprint,
    is_near_duplicate,
    normalized_l1,
)
from src.g2v_v4.feedback import build_feedback
from src.g2v_v4.generation import G2Vv4GenerationError, G2Vv4Generator
from src.g2v_v4.selection import select_candidate
from src.scenario.schema import CutInScenario


def v4_config():
    config = copy.deepcopy(load_config())
    config["g2v_v4"] = {
        "candidate_limit": 3,
        "retries_per_candidate": 1,
        "generation_deadline_seconds": 30,
        "near_duplicate_distance": 0.005,
        "critical_neighbors": 3,
        "region_bins": 4,
        "minimum_guided_step_fraction": 0.03,
        "fallback_adaptation_limit": 3,
        "selection_weights": {
            "critical_scenario_potential": 0.35,
            "batch_diversity": 0.10,
            "region_coverage": 0.10,
            "novelty": 0.20,
            "feedback_alignment": 0.15,
            "generation_reliability": 0.10,
        },
        "adaptation_step_fraction_by_outcome": {
            "too_safe": 0.05,
            "near_critical": 0.03,
            "critical_ttc": 0.03,
            "collision": 0.05,
        },
        "pilot": {
            "attempts_per_seed": 2,
            "seeds": [9401],
        },
    }
    return config


def scenario_data(
    scenario_id="source",
    initial_distance=20.0,
    ego=40.0,
    npc=30.0,
    cut_in_time=4.0,
):
    return {
        "scenario_id": scenario_id,
        "scenario_type": "cut_in",
        "ego_speed_kmh": ego,
        "npc_speed_kmh": npc,
        "initial_distance_m": initial_distance,
        "ego_lane": 1,
        "npc_lane": 2,
        "cut_in_time_s": cut_in_time,
        "traffic_density": "low",
        "weather": "clear",
        "simulation_duration_s": 15.0,
    }


def verification(**changes):
    result = {
        "valid": True,
        "simulation_completed": True,
        "collision": False,
        "min_ttc_s": 5.0,
        "ttc_status": "finite",
        "ttc_reason": "measured_finite",
        "min_distance_m": 12.0,
        "max_closing_speed_mps": 2.0,
    }
    result.update(changes)
    return result


class SequenceClient:
    def __init__(self, responses):
        self.responses = list(responses)
        self.prompts = []
        self.timeouts = []

    def generate_json(self, prompt, timeout_seconds=None):
        self.prompts.append(prompt)
        self.timeouts.append(timeout_seconds)
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response


def test_different_verifier_outcomes_create_actionably_different_feedback():
    config = v4_config()
    safe = build_feedback(
        verification(),
        scenario_data(),
        config["safety"],
    )
    collision = build_feedback(
        verification(collision=True, min_ttc_s=None),
        scenario_data(),
        config["safety"],
    )

    assert safe.outcome == "too_safe"
    assert safe.recommended_direction == "decrease"
    assert collision.outcome == "collision"
    assert collision.recommended_direction == "increase"
    assert safe.rationale != collision.rationale
    assert collision.scenario_parameters["initial_distance_m"] == 20.0


def test_missing_or_invalid_ttc_is_not_treated_as_safe_evidence():
    feedback = build_feedback(
        verification(min_ttc_s=None, ttc_status="insufficient_evidence"),
        scenario_data(),
        v4_config()["safety"],
    )

    assert feedback.outcome == "unknown_ttc"
    assert feedback.min_ttc_s is None
    assert feedback.adaptation_intent == "novelty_only"


def test_completed_feedback_reaches_next_llm_generation_prompt():
    config = v4_config()
    source = scenario_data()
    feedback = build_feedback(
        verification(min_ttc_s=1.5),
        source,
        config["safety"],
    ).as_dict()
    client = SequenceClient([scenario_data("response")])
    generator = G2Vv4Generator(client, config)

    candidates, trace = generator.generate_candidates(
        seed=72,
        limit=1,
        feedback=feedback,
        previous=source,
        history=[],
    )

    assert len(candidates) == 1
    assert trace[0]["status"] == "accepted_feasible"
    assert "near_critical" in client.prompts[0]
    assert "recommended_dimension" in client.prompts[0]
    assert "cut_in_time_s" in client.prompts[0]


def test_mutations_and_selection_recheck_strict_feasibility():
    config = v4_config()
    previous = CutInScenario(**scenario_data(
        initial_distance=12.01,
        ego=36.0,
        npc=18.0,
        cut_in_time=2.0,
    ))
    feedback = build_feedback(
        verification(min_ttc_s=5.0),
        previous.model_dump(),
        config["safety"],
    ).as_dict()
    adaptations = bounded_adaptations(previous, feedback, config, limit=1, seed=9)

    assert adaptations[0]["status"] == "rejected_infeasible"
    assert adaptations[0]["predicted_gap_at_cut_in_m"] <= 2.0

    infeasible = CutInScenario(**scenario_data(
        "boundary",
        initial_distance=12.0,
        ego=36.0,
        npc=18.0,
        cut_in_time=2.0,
    ))
    feasible = CutInScenario(**scenario_data("feasible"))
    selection = select_candidate(
        [infeasible, feasible],
        [],
        config,
        history=[],
    )

    assert selection.selected.scenario_id == "feasible"
    assert selection.rejected[0]["status"] == "rejected_infeasible_at_selection"


def test_canonical_fingerprints_and_near_duplicate_distance():
    config = v4_config()
    original = scenario_data("one")
    repeated = scenario_data("two")
    shifted = scenario_data("three", initial_distance=20.2)
    assert canonical_fingerprint(original, config) == canonical_fingerprint(repeated, config)
    assert normalized_l1(original, repeated, config) == 0.0
    assert is_near_duplicate(
        shifted,
        [{"parameters": original}],
        config,
        distance_threshold=0.005,
    )


def test_failed_generation_retries_are_recorded_and_not_returned_as_success():
    config = v4_config()
    client = SequenceClient([
        scenario_data(ego=100.0),
        scenario_data(ego=100.0),
    ])
    generator = G2Vv4Generator(client, config)
    retry_events = []

    with pytest.raises(G2Vv4GenerationError) as error:
        generator.generate_candidates(
            seed=81,
            limit=1,
            on_trace_update=retry_events.append,
        )

    assert error.value.category == "candidate_generation_failure"
    assert len(error.value.trace) == 2
    assert all(row["status"] == "rejected" for row in error.value.trace)
    assert [row["retry_index"] for row in retry_events] == [0, 1]
    assert generator.last_trace == error.value.trace


def test_malformed_json_is_classified_and_retried():
    config = v4_config()
    generator = G2Vv4Generator(
        SequenceClient(["{not-json", scenario_data()]),
        config,
    )

    candidates, trace = generator.generate_candidates(seed=82, limit=1)

    assert len(candidates) == 1
    assert trace[0]["category"] == "json_parse_error"
    assert trace[0]["retry_index"] == 0
    assert trace[1]["status"] == "accepted_feasible"


def test_fallback_mutation_is_feasibility_gated(tmp_path):
    from scripts.run_g2v_v4_pilot import _select

    config = v4_config()
    previous = CutInScenario(**scenario_data(
        initial_distance=15.0,
        ego=36.0,
        npc=18.0,
        cut_in_time=2.0,
    ))
    feedback = build_feedback(
        verification(min_ttc_s=5.0),
        previous.model_dump(),
        config["safety"],
    ).as_dict()
    history = [{"parameters": previous.model_dump(), "verification": verification()}]
    duplicate = CutInScenario(**previous.model_dump())
    events_path = tmp_path / "attempts.jsonl"

    selection, trace = _select(
        [duplicate],
        [{"candidate_index": 0, "scenario": duplicate.model_dump(), "status": "accepted_feasible"}],
        config,
        history,
        previous,
        feedback,
        seed=17,
        event_path=events_path,
        attempt_index=1,
    )

    assert selection.source == "fallback_mutation"
    assert selection.selected.scenario_id != previous.scenario_id
    assert trace[0]["status"] == "accepted_feasible"
    assert selection.selected.scenario_id in {
        row["scenario"]["scenario_id"] for row in trace
    }


def test_infeasible_fallback_is_recorded_and_never_selected(tmp_path):
    from scripts.run_g2v_v4_pilot import _select

    config = v4_config()
    previous = CutInScenario(**scenario_data(
        initial_distance=12.01,
        ego=36.0,
        npc=18.0,
        cut_in_time=2.0,
    ))
    feedback = build_feedback(
        verification(min_ttc_s=5.0),
        previous.model_dump(),
        config["safety"],
    ).as_dict()
    history = [{"parameters": previous.model_dump(), "verification": verification()}]
    events_path = tmp_path / "attempts.jsonl"

    with pytest.raises(ValueError, match="No feasible non-duplicate"):
        _select(
            [previous],
            [{"candidate_index": 0, "scenario": previous.model_dump(), "status": "accepted_feasible"}],
            config,
            history,
            previous,
            feedback,
            seed=18,
            event_path=events_path,
            attempt_index=2,
        )

    event_text = events_path.read_text(encoding="utf-8")
    assert "rejected_infeasible" in event_text
    assert "Predicted cut-in gap" in event_text


def test_retry_reliability_and_seed_based_scenario_id_are_reproducible():
    config = v4_config()
    responses = [scenario_data(ego=100.0), scenario_data()]
    first_client = SequenceClient(responses)
    first, first_trace = G2Vv4Generator(first_client, config).generate_candidates(
        seed=501,
        limit=1,
    )
    second, second_trace = G2Vv4Generator(
        SequenceClient([scenario_data(ego=100.0), scenario_data()]),
        config,
    ).generate_candidates(seed=501, limit=1)

    assert first[0].scenario_id == second[0].scenario_id
    assert first_trace[-1]["retry_count"] == 1
    assert first_trace[-1]["generation_reliability"] == 0.5
    assert second_trace[-1]["scenario"]["scenario_id"] == first[0].scenario_id


def test_selection_formula_is_auditable_and_deterministic_for_fixed_input():
    config = v4_config()
    first = CutInScenario(**scenario_data("first", initial_distance=20.0))
    second = CutInScenario(**scenario_data("second", initial_distance=25.0))
    trace = [
        {
            "candidate_index": 0,
            "scenario": first.model_dump(),
            "status": "accepted_feasible",
            "generation_reliability": 1.0,
        },
        {
            "candidate_index": 1,
            "scenario": second.model_dump(),
            "status": "accepted_feasible",
            "generation_reliability": 0.5,
        },
    ]

    result_a = select_candidate([first, second], trace, config, [])
    result_b = select_candidate([first, second], trace, config, [])

    assert result_a.selected.scenario_id == result_b.selected.scenario_id
    assert result_a.score == pytest.approx(sum(
        config["g2v_v4"]["selection_weights"][key] * value
        for key, value in result_a.components.items()
        if key in config["g2v_v4"]["selection_weights"]
    ))
    assert set(result_a.components) == {
        "critical_scenario_potential",
        "batch_diversity",
        "region_coverage",
        "novelty",
        "feedback_alignment",
        "generation_reliability",
        "score",
    }
    singleton = select_candidate([first], [trace[0]], config, [])
    assert singleton.components["batch_diversity"] == 0.5


def test_pilot_summary_uses_attempt_denominators_and_v3_safety_definitions():
    from scripts.run_g2v_v4_pilot import _summarize

    config = v4_config()
    valid_scenario = scenario_data("measured")
    records = [
        {
            "status": "completed",
            "scenario": valid_scenario,
            "verification": verification(
                min_ttc_s=0.8,
                min_distance_m=7.0,
                risk_level="CRITICAL",
                collision=False,
                min_cut_in_ttc_s=1.2,
                min_bounding_box_clearance_m=0.4,
            ),
            "duplicate_flag": False,
            "generation_trace": [],
        },
        {
            "status": "generation_failed",
            "scenario": None,
            "verification": None,
            "duplicate_flag": False,
            "generation_trace": [{"status": "rejected"}],
        },
    ]

    summary = _summarize(records, config, [9401])

    assert summary["attempts_recorded"] == 2
    assert summary["valid_completed_simulations"] == 1
    assert summary["generation_failures"] == 1
    assert summary["completion_rate_pct"] == 50.0
    assert summary["critical_scenario_rate_pct"] == 100.0
    assert summary["ttc_critical_event_rate_pct"] == 100.0
    assert summary["minimum_distance_violation_rate_pct"] == 100.0
    assert summary["safety_violation_rate_pct"] == 100.0
    assert summary["finite_min_cut_in_ttc_count"] == 1


def test_pilot_configuration_uses_new_seeds_and_freezes_objective_weights():
    from scripts.run_g2v_v4_pilot import DEFAULT_CONFIG, _load_config

    config = _load_config(DEFAULT_CONFIG)

    assert config["g2v_v4"]["pilot"]["seeds"] == [9401, 9402, 9403]
    assert config["g2v_v4"]["pilot"]["attempts_per_seed"] == 3
    assert sum(config["g2v_v4"]["selection_weights"].values()) == pytest.approx(1.0)
