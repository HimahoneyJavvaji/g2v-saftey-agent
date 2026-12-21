import copy
import json
from pathlib import Path

import pytest

from src.g2v_v4_1.adaptation import accepted_mutations, bounded_mutations
from src.g2v_v4_1.config import load_config, validate_config
from src.g2v_v4_1.constants import SELECTION_WEIGHTS
from src.g2v_v4_1.diversity import canonical_fingerprint, region_coverage_score
from src.g2v_v4_1.execution import (
    CandidateRejectedForExecution,
    execute_candidate,
)
from src.g2v_v4_1.feedback import build_feedback
from src.g2v_v4_1.generation import (
    G2Vv41GenerationError,
    G2Vv41Generator,
    generation_counts,
)
from src.g2v_v4_1.ids import deterministic_scenario_id
from src.g2v_v4_1.prompt import PROMPT_VERSION, build_generation_prompt
from src.g2v_v4_1.selection import score_candidate, select_candidate
from src.g2v_v4_1.trace import GenerationTraceRecorder
from src.g2v_v4_1.validation import validate_candidate
from src.scenario.schema import CutInScenario


ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "config" / "g2v_v4_1_development.yaml"


def config():
    return load_config(CONFIG_PATH)


def scenario_data(
    scenario_id="fixture",
    ego=40.0,
    npc=30.0,
    distance=20.0,
    cut_in_time=4.0,
):
    return {
        "scenario_id": scenario_id,
        "scenario_type": "cut_in",
        "ego_speed_kmh": ego,
        "npc_speed_kmh": npc,
        "initial_distance_m": distance,
        "ego_lane": 1,
        "npc_lane": 2,
        "cut_in_time_s": cut_in_time,
        "traffic_density": "low",
        "weather": "clear",
        "simulation_duration_s": 15.0,
    }


def safe_verification(**changes):
    row = {
        "valid": True,
        "simulation_completed": True,
        "collision": False,
        "min_ttc_s": 5.0,
        "ttc_status": "finite",
        "ttc_reason": "measured_finite",
        "min_distance_m": 12.0,
        "max_closing_speed_mps": 2.0,
        "cut_in_completed": True,
        "maneuver_status": "completed",
    }
    row.update(changes)
    return row


def history_row(parameters, verification):
    return {
        "parameters": parameters,
        "verification": verification,
    }


class SequenceClient:
    def __init__(self, responses):
        self.responses = list(responses)
        self.prompts = []
        self.timeouts = []

    def generate_text(self, prompt, timeout_seconds=None):
        self.prompts.append(prompt)
        self.timeouts.append(timeout_seconds)
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response


class RecordingSimulator:
    def __init__(self):
        self.calls = []

    def run(self, scenario, seed):
        self.calls.append((scenario, seed))
        return {"ran": True}


@pytest.mark.parametrize(
    "verification, expected",
    [
        (
            safe_verification(
                maneuver_status="failed",
                cut_in_completed=False,
                maneuver_failure_reason="route_failure",
                collision=True,
                min_ttc_s=None,
            ),
            "collision",
        ),
        (
            safe_verification(
                maneuver_status="failed",
                cut_in_completed=False,
                min_ttc_s=0.9,
            ),
            "critical_ttc",
        ),
        (
            safe_verification(
                maneuver_status="failed",
                cut_in_completed=False,
                maneuver_failure_reason="route_failure",
            ),
            "maneuver_incomplete",
        ),
    ],
)
def test_incomplete_maneuver_never_masks_independent_criticality(verification, expected):
    feedback = build_feedback(verification, scenario_data(), config()["safety"])
    assert feedback.feedback_outcome == expected
    assert feedback.maneuver_completed is False
    if expected == "collision":
        assert feedback.collision_detected is True
        assert feedback.safety_verification_pass is False
    elif expected == "critical_ttc":
        assert feedback.critical_ttc_detected is True
        assert feedback.min_ttc_s == pytest.approx(0.9)
        assert feedback.safety_verification_pass is False
    else:
        assert feedback.collision_detected is False
        assert feedback.critical_ttc_detected is False
        assert feedback.feedback_outcome != "too_safe"
        assert feedback.safety_verification_pass is True


def test_completed_safe_outcome_requires_complete_target_maneuver():
    feedback = build_feedback(safe_verification(), scenario_data(), config()["safety"])
    assert feedback.maneuver_status == "completed"
    assert feedback.maneuver_completed is True
    assert feedback.feedback_outcome == "too_safe"
    assert feedback.safety_verification_pass is True


@pytest.mark.parametrize(
    "ttc, distance, expected_outcome, expected_pass",
    [
        (1.0, 8.0, "near_critical", True),
        (2.0, 8.0, "too_safe", True),
        (0.999, 8.0, "critical_ttc", False),
        (3.0, 7.999, "near_critical", False),
    ],
)
def test_frozen_safety_threshold_boundaries(ttc, distance, expected_outcome, expected_pass):
    feedback = build_feedback(
        safe_verification(min_ttc_s=ttc, min_distance_m=distance),
        scenario_data(),
        config()["safety"],
    )
    assert feedback.feedback_outcome == expected_outcome
    assert feedback.safety_verification_pass is expected_pass


def test_distance_violation_fails_complete_safety_criteria_without_collision():
    feedback = build_feedback(
        safe_verification(min_distance_m=7.99),
        scenario_data(),
        config()["safety"],
    )
    assert feedback.collision_detected is False
    assert feedback.distance_violation_detected is True
    assert feedback.safety_verification_pass is False
    assert feedback.feedback_outcome == "near_critical"


def test_missing_measurements_remain_unknown_and_are_not_imputed():
    feedback = build_feedback(
        safe_verification(
            min_ttc_s=None,
            min_distance_m=None,
            max_closing_speed_mps=None,
        ),
        scenario_data(),
        config()["safety"],
    )
    assert feedback.min_ttc_s is None
    assert feedback.min_distance_m is None
    assert feedback.closing_speed_mps is None
    assert feedback.critical_ttc_detected is None
    assert feedback.distance_violation_detected is None
    assert feedback.safety_verification_pass is None
    assert feedback.feedback_outcome == "unknown"


def test_feedback_preserves_measured_values_even_if_invalid():
    feedback = build_feedback(
        safe_verification(
            min_ttc_s=-0.2,
            min_ttc_timestamp_s=2.5,
            min_cut_in_ttc_s=0.8,
            min_cut_in_ttc_timestamp_s=2.4,
            min_distance_m=3.25,
            max_closing_speed_mps=7.1,
            collision_timestamp_s=4.0,
            collision_callback_count=3,
            collision_events=[{"timestamp_run_relative_s": 4.0}],
        ),
        scenario_data(),
        config()["safety"],
    )
    assert feedback.min_ttc_s == pytest.approx(-0.2)
    assert feedback.ttc_status == "invalid_measurement"
    assert feedback.min_distance_m == pytest.approx(3.25)
    assert feedback.closing_speed_mps == pytest.approx(7.1)
    assert feedback.max_closing_speed_mps == pytest.approx(7.1)
    assert feedback.min_ttc_timestamp_s == pytest.approx(2.5)
    assert feedback.min_cut_in_ttc_s == pytest.approx(0.8)
    assert feedback.min_cut_in_ttc_timestamp_s == pytest.approx(2.4)
    assert feedback.collision_timestamp_s == pytest.approx(4.0)
    assert feedback.collision_callback_count == 3
    assert feedback.collision_events == [{"timestamp_run_relative_s": 4.0}]
    assert feedback.distance_violation_detected is True
    assert feedback.safety_verification_pass is False


def test_feedback_unknown_when_maneuver_execution_state_is_missing():
    verification = safe_verification()
    verification.pop("cut_in_completed")
    verification.pop("maneuver_status")
    feedback = build_feedback(verification, scenario_data(), config()["safety"])
    assert feedback.maneuver_status == "unknown"
    assert feedback.maneuver_completed is None
    assert feedback.feedback_outcome == "unknown"


def test_incomplete_simulation_with_safe_partial_samples_does_not_pass():
    feedback = build_feedback(
        safe_verification(simulation_completed=False),
        scenario_data(),
        config()["safety"],
    )
    assert feedback.safety_verification_pass is None
    assert feedback.feedback_outcome == "unknown"


def test_empty_and_one_class_criticality_archives_are_neutral():
    cfg = config()
    candidate = CutInScenario(**scenario_data())
    base = score_candidate(candidate, {}, [candidate], [], None, None, cfg)
    assert base["components"]["critical_scenario_potential"] == 0.5
    assert base["critical_potential_evidence"] == {
        "positive_count": 0,
        "negative_count": 0,
        "effective_labeled_sample_count": 0,
    }

    positive = history_row(
        scenario_data(),
        safe_verification(collision=True),
    )
    positive_score = score_candidate(
        candidate, {}, [candidate], [positive], None, None, cfg
    )
    assert positive_score["components"]["critical_scenario_potential"] == 0.5
    assert positive_score["critical_potential_evidence"] == {
        "positive_count": 1,
        "negative_count": 0,
        "effective_labeled_sample_count": 1,
    }

    negative = history_row(scenario_data(), safe_verification())
    negative_score = score_candidate(
        candidate, {}, [candidate], [negative], None, None, cfg
    )
    assert negative_score["components"]["critical_scenario_potential"] == 0.5
    assert negative_score["critical_potential_evidence"] == {
        "positive_count": 0,
        "negative_count": 1,
        "effective_labeled_sample_count": 1,
    }


def test_incomplete_noncritical_and_missing_ttc_are_not_negative_examples():
    cfg = config()
    candidate = CutInScenario(**scenario_data())
    incomplete = history_row(
        scenario_data(),
        safe_verification(cut_in_completed=False, maneuver_status="failed"),
    )
    missing_ttc = history_row(
        scenario_data(distance=25.0),
        safe_verification(min_ttc_s=None),
    )
    scored = score_candidate(
        candidate, {}, [candidate], [incomplete, missing_ttc], None, None, cfg
    )
    assert scored["components"]["critical_scenario_potential"] == 0.5
    assert scored["critical_potential_evidence"] == {
        "positive_count": 0,
        "negative_count": 0,
        "effective_labeled_sample_count": 0,
    }


def test_critical_collision_and_ttc_remain_positive_on_failed_maneuver():
    cfg = config()
    candidate = CutInScenario(**scenario_data())
    collision = history_row(
        scenario_data(),
        safe_verification(
            collision=True,
            cut_in_completed=False,
            maneuver_status="failed",
        ),
    )
    low_ttc = history_row(
        scenario_data(distance=25.0),
        safe_verification(
            min_ttc_s=0.5,
            cut_in_completed=False,
            maneuver_status="failed",
        ),
    )
    scored = score_candidate(
        candidate, {}, [candidate], [collision, low_ttc], None, None, cfg
    )
    assert scored["critical_potential_evidence"] == {
        "positive_count": 2,
        "negative_count": 0,
        "effective_labeled_sample_count": 2,
    }
    assert scored["components"]["critical_scenario_potential"] == 0.5


def test_mixed_class_criticality_uses_inverse_distance_v4_logic():
    cfg = config()
    candidate_data = scenario_data(distance=20.0)
    candidate = CutInScenario(**candidate_data)
    positive = history_row(
        candidate_data,
        safe_verification(collision=True),
    )
    negative = history_row(
        scenario_data(distance=40.0),
        safe_verification(),
    )
    scored = score_candidate(
        candidate, {}, [candidate], [positive, negative], None, None, cfg
    )
    assert scored["critical_potential_evidence"] == {
        "positive_count": 1,
        "negative_count": 1,
        "effective_labeled_sample_count": 2,
    }
    assert scored["components"]["critical_scenario_potential"] > 0.99


def test_region_score_is_neutral_versioned_and_does_not_change_other_weights():
    cfg = config()
    one = scenario_data()
    two = scenario_data(distance=30.0)
    result = region_coverage_score(two, [{"parameters": one}], cfg)
    assert result == {
        "score": 0.5,
        "version": "neutral_v1",
        "discriminative": False,
        "reason": "region coverage remains neutral pending independent evaluation",
    }
    assert cfg["g2v_v4_1"]["selection_weights"] == SELECTION_WEIGHTS


def test_selection_records_evidence_and_resolves_ties_deterministically():
    cfg = config()
    first = CutInScenario(**scenario_data("first"))
    second = CutInScenario(**scenario_data("second"))
    trace = [
        {"status": "accepted_feasible", "scenario": first.model_dump()},
        {"status": "accepted_feasible", "scenario": second.model_dump()},
    ]
    left = select_candidate([first, second], trace, cfg, [])
    right = select_candidate([first, second], trace, cfg, [])
    assert left.selected.scenario_id == "first"
    assert right.selected.scenario_id == left.selected.scenario_id
    assert left.components["region_coverage"] == 0.5
    assert left.ranked[0]["critical_potential_evidence"]["effective_labeled_sample_count"] == 0
    assert left.ranked[0]["region_coverage_discriminative"] is False
    assert left.score == pytest.approx(sum(
        SELECTION_WEIGHTS[name] * value
        for name, value in left.components.items()
    ))


def test_score_calculation_is_reproducible_on_synthetic_offline_fixture():
    cfg = config()
    candidate = CutInScenario(**scenario_data())
    history = [
        history_row(scenario_data(distance=22.0), safe_verification()),
        history_row(
            scenario_data(distance=30.0),
            safe_verification(collision=True),
        ),
    ]
    first = score_candidate(candidate, {}, [candidate], history, None, None, cfg)
    second = score_candidate(candidate, {}, [candidate], history, None, None, cfg)
    assert first == second
    assert first["components"]["region_coverage"] == 0.5
    assert first["critical_potential_evidence"]["effective_labeled_sample_count"] == 2


def test_scenario_ids_are_deterministic_and_distinct_for_distinct_inputs():
    params = scenario_data()
    first = deterministic_scenario_id(7, 1, 0, params)
    repeated = deterministic_scenario_id(7, 1, 0, params)
    other_index = deterministic_scenario_id(7, 2, 0, params)
    other_params = deterministic_scenario_id(7, 1, 0, scenario_data(distance=21.0))
    assert first == repeated
    assert first != other_index
    assert first != other_params


@pytest.mark.parametrize("scenario_id", [None, 1234])
def test_missing_or_numeric_llm_scenario_id_is_ignored_and_replaced(scenario_id):
    cfg = config()
    data = scenario_data()
    if scenario_id is None:
        data.pop("scenario_id")
    else:
        data["scenario_id"] = scenario_id
    candidate, parsed, decision = G2Vv41Generator._parse_and_validate(
        G2Vv41Generator(SequenceClient([]), cfg),
        data,
        master_seed=111,
        candidate_index=0,
        retry_index=0,
    )
    assert candidate.scenario_id.startswith("g2v4-1-")
    assert candidate.scenario_id != scenario_id
    assert parsed.get("scenario_id") == scenario_id
    assert decision["feasible"] is True


def test_invalid_scenario_parameters_still_fail_schema_or_config_validation():
    cfg = config()
    response = scenario_data(ego=100.0)
    with pytest.raises(ValueError):
        G2Vv41Generator._parse_and_validate(
            G2Vv41Generator(SequenceClient([]), cfg),
            response,
            3,
            0,
            0,
        )


@pytest.mark.parametrize(
    "distance, expected",
    [
        (12.0, False),
        (12.000001, True),
    ],
)
def test_strict_feasibility_boundary_is_unchanged(distance, expected):
    cfg = config()
    candidate = CutInScenario(**scenario_data(
        ego=36.0,
        npc=18.0,
        distance=distance,
        cut_in_time=2.0,
    ))
    decision = validate_candidate(candidate, cfg)
    assert decision["predicted_gap_at_cut_in_m"] == pytest.approx(
        distance - 10.0
    )
    assert decision["feasible"] is expected
    if not expected:
        assert decision["predicted_gap_at_cut_in_m"] == pytest.approx(2.0)
        assert "greater than 2.0" in decision["rejection_reason"]


def test_generation_prompt_has_equation_bounds_and_strict_rejection_language():
    cfg = config()
    prompt = build_generation_prompt(cfg, 91, 0, 1)
    assert (
        "gap_at_cut_in = initial_distance_m + "
        "((npc_speed_kmh - ego_speed_kmh) / 3.6) * cut_in_time_s"
    ) in prompt
    assert "gap_at_cut_in > 2.0 m" in prompt
    assert "strictly greater; equality is rejected" in prompt
    for field in cfg["scenario"]["bounds"]:
        assert field in prompt
    assert "Do not include or generate scenario_id" in prompt
    assert 'scenario_type value is "cut_in"' in prompt
    assert PROMPT_VERSION == "g2v_v4_1_prompt_v2"


def test_generation_prompt_projects_out_raw_collision_and_carla_trace_data():
    cfg = config()
    collision_events = [
        {
            "timestamp_run_relative_s": float(index),
            "normal_impulse_world_n_s": {"x": 1.0, "y": 2.0, "z": 3.0},
            "other_actor_type_id": "vehicle.audi.tt",
        }
        for index in range(155)
    ]
    feedback = build_feedback(
        safe_verification(
            collision=True,
            collision_events=collision_events,
            min_ttc_s=0.8,
        ),
        scenario_data(),
        cfg["safety"],
    ).as_dict()
    history = [{
        "parameters": scenario_data(),
        "verification": {
            **safe_verification(collision=True),
            "collision_events": collision_events,
            "samples": [{"timestamp_run_relative_s": 14.4}],
        },
        "structured_feedback": feedback,
        "attempt_status": "completed",
    }]
    prompt = build_generation_prompt(
        cfg,
        950102,
        0,
        3,
        feedback=feedback,
        previous=scenario_data(),
        history=history,
    )
    assert "collision_events" not in prompt
    assert "normal_impulse_world_n_s" not in prompt
    assert "timestamp_run_relative_s" not in prompt
    assert "collision_detected" in prompt
    assert "min_ttc_s" in prompt


def test_original_cut_in_enum_mismatch_is_rejected_then_retry_accepts_valid_shape():
    cfg = config()
    malformed = scenario_data()
    malformed["scenario_type"] = "CutIn"
    valid = scenario_data()
    client = SequenceClient([malformed, valid])
    candidates, trace = G2Vv41Generator(client, cfg).generate_candidates(950100, 1)
    rejected = next(row for row in trace if row["status"] == "rejected")
    accepted = next(
        row for row in trace if row["status"] == "accepted_feasible"
    )
    retry_prompt = client.prompts[1]
    assert rejected["validation_category"] == "scenario_schema_invalid"
    assert "Input should be 'cut_in'" in rejected["rejection_reason"]
    assert rejected["parsed_candidate"]["scenario_type"] == "CutIn"
    assert 'scenario_type value is "cut_in"' in retry_prompt
    assert len(candidates) == 1
    assert accepted["scenario"]["scenario_type"] == "cut_in"


def test_retry_includes_actual_rejection_reason_gap_and_parameters():
    cfg = config()
    rejected = {
        "parsed_candidate": scenario_data(
            ego=36.0,
            npc=18.0,
            distance=12.0,
            cut_in_time=2.0,
        ),
        "computed_gap_at_cut_in_m": 2.0,
        "rejection_reason": "Predicted cut-in gap 2.000000 m must be greater than 2.0 m",
    }
    prompt = build_generation_prompt(
        cfg, 7, 0, 1, retry_rejection=rejected
    )
    assert rejected["rejection_reason"] in prompt
    assert "2.0 m" in prompt
    assert '"ego_speed_kmh": 36.0' in prompt
    assert '"initial_distance_m": 12.0' in prompt
    assert "Generate a new candidate" in prompt


def test_retry_records_each_response_separately_and_counts_second_call_requests():
    cfg = config()
    bad = scenario_data(ego=36.0, npc=18.0, distance=12.0, cut_in_time=2.0)
    good = scenario_data()
    client = SequenceClient([bad, good])
    generator = G2Vv41Generator(client, cfg)
    candidates, trace = generator.generate_candidates(202, 1)
    assert len(candidates) == 1
    rejected = next(row for row in trace if row["status"] == "rejected")
    accepted = next(
        row for row in trace if row["status"] == "accepted_feasible"
    )
    starts = [row for row in trace if row.get("event") == "request_started"]
    assert [row["retry_index"] for row in starts] == [0, 1]
    assert rejected["accepted"] is False
    assert rejected["raw_response"] == json.dumps(bad, sort_keys=True)
    assert rejected["parsed_candidate"] == bad
    assert rejected["computed_gap_at_cut_in_m"] == pytest.approx(2.0)
    assert accepted["accepted"] is True
    assert accepted["scenario"]["scenario_id"] == candidates[0].scenario_id
    assert accepted["config_version"] == "g2v-v4.1"
    assert len(starts[0]["prompt_hash"]) == 64
    assert starts[0]["prompt"]
    assert "2.000000 m must be greater" in client.prompts[1]
    counts = generation_counts(trace)
    assert counts == {
        "request_count": 2,
        "response_count": 2,
        "rejection_event_count": 1,
        "request_failure_count": 0,
        "retry_request_count": 1,
        "second_call_request_count": 1,
    }


def test_retry_counters_distinguish_transport_failure_from_rejected_response():
    from src.g2v_v4_1.client import OllamaTransportError

    cfg = config()
    client = SequenceClient([
        OllamaTransportError("transport unavailable"),
        scenario_data(),
    ])
    candidates, trace = G2Vv41Generator(client, cfg).generate_candidates(205, 1)
    assert len(candidates) == 1
    failed = next(row for row in trace if row["status"] == "rejected")
    response = next(
        row for row in trace if row["status"] == "accepted_feasible"
    )
    assert failed["response_received"] is False
    assert response["response_received"] is True
    assert generation_counts(trace) == {
        "request_count": 2,
        "response_count": 1,
        "rejection_event_count": 0,
        "request_failure_count": 1,
        "retry_request_count": 1,
        "second_call_request_count": 1,
    }


def test_ollama_timeout_is_classified_separately_from_transport_failure():
    from src.g2v_v4_1.client import OllamaTransportError

    cfg = config()
    client = SequenceClient([
        OllamaTransportError("Ollama request failed: timed out"),
        scenario_data(),
    ])
    _, trace = G2Vv41Generator(client, cfg).generate_candidates(207, 1)
    timed_out = next(
        row
        for row in trace
        if row.get("validation_category") == "llm_timeout"
    )
    assert "timed out" in timed_out["rejection_reason"]


def test_generation_is_reproducible_for_identical_seed_and_configuration():
    cfg = config()
    first, _ = G2Vv41Generator(
        SequenceClient([scenario_data()]), cfg
    ).generate_candidates(1201, 1)
    second, _ = G2Vv41Generator(
        SequenceClient([scenario_data()]), cfg
    ).generate_candidates(1201, 1)
    assert first[0].scenario_id == second[0].scenario_id
    assert first[0].model_dump() == second[0].model_dump()


def test_malformed_response_retains_raw_text_and_parse_error():
    cfg = config()
    raw = '{"ego_speed_kmh":'
    client = SequenceClient([raw, scenario_data()])
    candidates, trace = G2Vv41Generator(client, cfg).generate_candidates(203, 1)
    assert len(candidates) == 1
    rejected = next(row for row in trace if row["status"] == "rejected")
    assert rejected["raw_response"] == raw
    assert rejected["validation_category"] == "json_parse_error"
    assert "invalid_json" in rejected["rejection_reason"]
    assert rejected["parsed_candidate"] is None


def test_invalid_parameter_response_is_rejected_with_payload_and_reason():
    cfg = config()
    invalid = scenario_data(ego=100.0)
    with pytest.raises(G2Vv41GenerationError) as error:
        G2Vv41Generator(SequenceClient([invalid, invalid]), cfg).generate_candidates(
            206, 1
        )
    row = next(
        item for item in error.value.trace if item["status"] == "rejected"
    )
    assert row["validation_category"] == "scenario_configuration_invalid"
    assert row["parsed_candidate"]["ego_speed_kmh"] == 100.0
    assert row["raw_response"] == json.dumps(invalid, sort_keys=True)
    assert row["rejection_reason"]


def test_rejected_response_can_be_persisted_without_overwriting(tmp_path):
    path = tmp_path / "attempts" / "generation.jsonl"
    record = GenerationTraceRecorder(path)
    record({"status": "rejected", "raw_response": "bad", "parsed_candidate": None})
    record({"status": "accepted_feasible", "raw_response": "{}"})
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    assert [row["status"] for row in rows] == ["rejected", "accepted_feasible"]
    assert rows[0]["raw_response"] == "bad"
    with pytest.raises(FileExistsError):
        GenerationTraceRecorder(path)
    assert len(path.read_text(encoding="utf-8").splitlines()) == 2


def test_raw_ollama_client_returns_unparsed_inner_text_without_network(monkeypatch):
    from src.g2v_v4_1 import client as client_module

    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return None

        def read(self):
            return json.dumps({"response": "{malformed"}).encode("utf-8")

    monkeypatch.setattr(
        client_module.urllib.request,
        "urlopen",
        lambda *_args, **_kwargs: FakeResponse(),
    )
    raw = client_module.OllamaRawClient(
        "http://127.0.0.1:11434", "offline-test"
    ).generate_text("prompt")
    assert raw == "{malformed"


def test_no_rejected_candidate_is_returned_for_selection_or_execution():
    cfg = config()
    bad = scenario_data(ego=36.0, npc=18.0, distance=12.0, cut_in_time=2.0)
    with pytest.raises(G2Vv41GenerationError) as error:
        G2Vv41Generator(SequenceClient([bad, bad]), cfg).generate_candidates(204, 1)
    assert any(row["status"] == "request_started" for row in error.value.trace)
    assert all(
        row["status"] != "accepted_feasible"
        for row in error.value.trace
    )
    assert any(row["status"] == "rejected" for row in error.value.trace)
    rejected = next(
        row for row in error.value.trace if row["status"] == "rejected"
    )
    assert rejected["accepted"] is False

    feasible = CutInScenario(**scenario_data())
    infeasible = CutInScenario(**scenario_data(
        scenario_id="infeasible",
        ego=36.0,
        npc=18.0,
        distance=12.0,
        cut_in_time=2.0,
    ))
    selected = select_candidate([infeasible, feasible], [], cfg, [])
    assert selected.selected.scenario_id == "fixture"
    assert selected.rejected[0]["status"] == "rejected_infeasible_at_selection"
    assert all(row["scenario"]["scenario_id"] != "infeasible" for row in selected.ranked)


def test_mutations_are_validated_and_rejected_mutations_cannot_be_fallback_selected():
    cfg = config()
    previous = CutInScenario(**scenario_data(
        ego=36.0,
        npc=18.0,
        distance=12.01,
        cut_in_time=2.0,
    ))
    feedback = {
        "feedback_outcome": "near_critical",
        "recommended_dimension": "cut_in_time_s",
        "recommended_direction": "increase",
    }
    rows = bounded_mutations(previous, feedback, cfg, limit=1, master_seed=9)
    assert len(rows) == 1
    assert rows[0]["status"] == "rejected_infeasible"
    assert rows[0]["computed_gap_at_cut_in_m"] <= 2.0
    assert accepted_mutations(rows) == []


def test_feasible_fallback_mutation_is_gated_before_selection():
    cfg = config()
    previous = CutInScenario(**scenario_data())
    feedback = {
        "feedback_outcome": "collision",
        "recommended_dimension": "initial_distance_m",
        "recommended_direction": "increase",
    }
    rows = bounded_mutations(previous, feedback, cfg, limit=1, master_seed=19)
    fallback = accepted_mutations(rows)
    assert len(fallback) == 1
    result = select_candidate(
        fallback,
        [{
            "status": "accepted_feasible",
            "scenario": fallback[0].model_dump(),
            "generation_reliability": 1.0,
        }],
        cfg,
        history=[history_row(previous.model_dump(), safe_verification())],
        previous=previous.model_dump(),
        feedback=feedback,
        source="fallback_mutation",
    )
    assert result.source == "fallback_mutation"
    assert result.selected.scenario_id == fallback[0].scenario_id


def test_final_execution_gate_prevents_infeasible_simulator_call():
    cfg = config()
    simulator = RecordingSimulator()
    infeasible = CutInScenario(**scenario_data(
        ego=36.0,
        npc=18.0,
        distance=12.0,
        cut_in_time=2.0,
    ))
    with pytest.raises(CandidateRejectedForExecution):
        execute_candidate(simulator, infeasible, 44, cfg)
    assert simulator.calls == []

    feasible = CutInScenario(**scenario_data())
    assert execute_candidate(simulator, feasible, 44, cfg) == {"ran": True}
    assert simulator.calls == [(feasible, 44)]


def test_config_refuses_any_safety_threshold_or_selection_weight_change():
    cfg = config()
    bad_safety = copy.deepcopy(cfg)
    bad_safety["safety"]["small_distance_threshold_m"] = 7.0
    with pytest.raises(ValueError, match="frozen"):
        validate_config(bad_safety)
    bad_weights = copy.deepcopy(cfg)
    bad_weights["g2v_v4_1"]["selection_weights"]["region_coverage"] = 0.11
    with pytest.raises(ValueError, match="weights"):
        validate_config(bad_weights)
    bad_retry_budget = copy.deepcopy(cfg)
    bad_retry_budget["g2v_v4_1"]["retries_per_candidate"] = 2
    with pytest.raises(ValueError, match="retry budget"):
        validate_config(bad_retry_budget)


def test_canonical_fingerprint_ignores_identifier_but_tracks_parameters():
    cfg = config()
    assert canonical_fingerprint(scenario_data("a"), cfg) == canonical_fingerprint(
        scenario_data("b"), cfg
    )
    assert canonical_fingerprint(scenario_data(), cfg) != canonical_fingerprint(
        scenario_data(distance=20.1), cfg
    )
