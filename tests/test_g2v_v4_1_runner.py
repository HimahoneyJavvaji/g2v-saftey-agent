import hashlib
import json
from pathlib import Path

import pytest

from src.g2v_v4_1.config import load_config
from src.g2v_v4_1.execution import execute_candidate
from src.g2v_v4_1.runner import G2Vv41ExperimentRunner
from src.g2v_v4_1.selection import G2Vv41Selection
from src.scenario.schema import CutInScenario


ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "config" / "g2v_v4_1_development.yaml"


def _scenario(index):
    return {
        "scenario_id": index,
        "scenario_type": "cut_in",
        "ego_speed_kmh": 40.0 + index,
        "npc_speed_kmh": 30.0,
        "initial_distance_m": 20.0 + index,
        "ego_lane": 1,
        "npc_lane": 2,
        "cut_in_time_s": 4.0,
        "traffic_density": "low",
        "weather": "clear",
        "simulation_duration_s": 15.0,
    }


class FakeOllama:
    def __init__(self, responses):
        self.responses = list(responses)
        self.prompts = []

    def generate_text(self, prompt, timeout_seconds=None):
        self.prompts.append(prompt)
        response = self.responses.pop(0)
        return response if isinstance(response, str) else json.dumps(response)


class FakeCarla:
    def __init__(self, results=None, error=None):
        self.results = list(results or [])
        self.error = error
        self.calls = []

    def run(self, candidate, seed):
        self.calls.append((candidate.scenario_id, seed))
        if self.error is not None:
            raise self.error
        return self.results.pop(0)


def _raw_simulation(
    completed_maneuver=True,
    measurements_available=True,
):
    sample = {
        "timestamp_s": 1.0,
        "distance_m": 12.0 if measurements_available else None,
        "ttc_s": 3.0 if measurements_available else None,
        "ttc_status": (
            "finite" if measurements_available else "insufficient_evidence"
        ),
        "ttc_reason": (
            "measured_finite" if measurements_available else "not_measured"
        ),
        "closing_speed_mps": 1.2 if measurements_available else None,
        "npc_cut_in_completed": completed_maneuver,
        "npc_maneuver_status": (
            "completed" if completed_maneuver else "failed"
        ),
        "npc_maneuver_failure_reason": (
            None if completed_maneuver else "target_lane_not_reached"
        ),
        "npc_lane_transition_status": (
            "reached_target" if completed_maneuver else "failed"
        ),
    }
    return {
        "samples": [sample],
        "collision": False,
        "completed": True,
        "collision_timestamp_s": None,
        "collision_timestamp_raw_s": None,
        "simulation_start_timestamp_s": 100.0,
        "collision_events": [],
    }


def _responses(count):
    return [_scenario(index) for index in range(count)]


def _events(path):
    return [
        json.loads(line)
        for line in (path / "attempts.jsonl").read_text(
            encoding="utf-8"
        ).splitlines()
    ]


def test_runner_persists_feedback_measurements_and_durable_generation_traces(
    tmp_path,
    monkeypatch,
):
    config = load_config(CONFIG_PATH)
    config_bytes = CONFIG_PATH.read_bytes()
    client = FakeOllama(_responses(9))
    simulator = FakeCarla([
        _raw_simulation(completed_maneuver=True),
        _raw_simulation(
            completed_maneuver=False,
            measurements_available=False,
        ),
        _raw_simulation(completed_maneuver=True),
    ])

    import src.g2v_v4_1.runner as runner_module

    real_handoff = execute_candidate
    handoffs = []

    def handoff_spy(sim, candidate, seed, cfg):
        handoffs.append(candidate.scenario_id)
        return real_handoff(sim, candidate, seed, cfg)

    monkeypatch.setattr(runner_module, "execute_candidate", handoff_spy)
    runner = G2Vv41ExperimentRunner(
        config,
        simulator,
        client,
        output_root=tmp_path / "runs",
        config_snapshot=config_bytes,
        experiment_id="offline-runner-test",
    )
    run_path = runner.run(master_seed=801, attempts=3)

    assert len(handoffs) == 3
    assert len(simulator.calls) == 3
    assert (run_path / "config.yaml").read_bytes() == config_bytes
    metadata = json.loads((run_path / "metadata.json").read_text(encoding="utf-8"))
    assert metadata["configuration_sha256"] == hashlib.sha256(config_bytes).hexdigest()
    assert metadata["master_seed"] == 801
    assert metadata["resume_supported"] is True

    records = [row for row in _events(run_path) if row["event"] == "attempt_result"]
    assert len(records) == 3
    assert records[0]["status"] == "completed"
    assert records[1]["status"] == "simulation_completed_maneuver_incomplete"
    assert records[2]["status"] == "completed"
    assert records[1]["simulation_completed"] is True
    assert records[1]["maneuver_status"] == "failed"
    assert records[1]["maneuver_completed"] is False
    assert records[1]["feedback_outcome"] == "maneuver_incomplete"
    assert records[1]["safety_measurements"]["min_ttc_s"] is None
    assert records[1]["safety_measurements"]["min_distance_m"] is None
    assert records[1]["safety_measurements"]["max_closing_speed_mps"] is None
    assert records[1]["structured_feedback"]["safety_verification_pass"] is None
    assert records[2]["feedback_used_for_generation"]["feedback_outcome"] == (
        "maneuver_incomplete"
    )
    assert "maneuver_incomplete" in client.prompts[6]

    for record in records:
        assert record["selected_candidate_id"] in record["accepted_candidate_ids"]
        assert record["configuration_sha256"] == metadata["configuration_sha256"]
        assert record["generation_trace_path"]
    trace_paths = [run_path / row["generation_trace_path"] for row in records]
    assert len(set(trace_paths)) == 3
    for trace_path in trace_paths:
        trace_rows = [
            json.loads(line)
            for line in trace_path.read_text(encoding="utf-8").splitlines()
        ]
        starts = [
            row for row in trace_rows if row.get("event") == "request_started"
        ]
        responses = [
            row for row in trace_rows if row.get("status") == "accepted_feasible"
        ]
        assert len(starts) == 3
        assert len(responses) == 3
        assert all(row["prompt"] for row in starts)
        assert all(row["raw_response"] for row in responses)

    summary = json.loads((run_path / "summary.json").read_text(encoding="utf-8"))
    assert summary["carla_simulations_completed"] == 3
    assert summary["valid_verifications"] == 3
    assert summary["pilot_or_full_experiment_claim"] is False


def test_generation_failures_are_preserved_and_experiment_restart_refuses_overwrite(
    tmp_path,
):
    config = load_config(CONFIG_PATH)
    client = FakeOllama(["not-json"] * 6)
    simulator = FakeCarla()
    runner = G2Vv41ExperimentRunner(
        config,
        simulator,
        client,
        output_root=tmp_path / "runs",
        experiment_id="generation-error-run",
    )
    run_path = runner.run(master_seed=802, attempts=1)
    result = next(
        row for row in _events(run_path) if row["event"] == "attempt_result"
    )
    assert result["status"] == "generation_failed"
    assert result["generation_counts"]["rejection_event_count"] == 6
    assert result["generation_counts"]["second_call_request_count"] == 3
    assert simulator.calls == []

    trace_path = run_path / result["generation_trace_path"]
    trace_before = trace_path.read_bytes()
    event_log_before = (run_path / "attempts.jsonl").read_bytes()
    with pytest.raises(FileExistsError):
        G2Vv41ExperimentRunner(
            config,
            FakeCarla(),
            FakeOllama(_responses(3)),
            output_root=tmp_path / "runs",
            experiment_id="generation-error-run",
        ).run(master_seed=802, attempts=1)
    assert trace_path.read_bytes() == trace_before
    assert (run_path / "attempts.jsonl").read_bytes() == event_log_before


def test_resume_appends_after_orphaned_legacy_attempt_without_overwrite(tmp_path):
    config = load_config(CONFIG_PATH)
    config_bytes = CONFIG_PATH.read_bytes()
    experiment_id = "legacy-orphan-resume"
    output_root = tmp_path / "runs"
    original_runner = G2Vv41ExperimentRunner(
        config,
        FakeCarla([_raw_simulation()]),
        FakeOllama(_responses(9)),
        output_root=output_root,
        config_snapshot=config_bytes,
        experiment_id=experiment_id,
    )
    run_path = original_runner.run(
        master_seed=812,
        attempts=3,
        target_completed=1,
    )

    attempts_path = run_path / "attempts.jsonl"
    original_events = attempts_path.read_bytes()
    original_start = original_events.splitlines(keepends=True)[0]
    original_trace_path = (
        run_path
        / "generation_traces"
        / "attempt-0000-seed-81200.jsonl"
    )
    original_trace = original_trace_path.read_bytes()
    attempts_path.write_bytes(original_start)
    (run_path / "summary.json").unlink()
    metadata_path = run_path / "metadata.json"
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    metadata["resume_supported"] = False
    metadata_path.write_text(
        json.dumps(metadata, sort_keys=True, indent=2) + "\n",
        encoding="utf-8",
    )
    original_metadata = metadata_path.read_bytes()
    prior_log_hash = hashlib.sha256(original_start).hexdigest()

    resumed = G2Vv41ExperimentRunner(
        config,
        FakeCarla([_raw_simulation()]),
        FakeOllama(_responses(3)),
        output_root=output_root,
        config_snapshot=config_bytes,
        experiment_id=experiment_id,
        resume=True,
    )
    resumed_path = resumed.run(
        master_seed=812,
        attempts=3,
        target_completed=1,
    )

    assert resumed_path == run_path
    assert metadata_path.read_bytes() == original_metadata
    assert attempts_path.read_bytes().startswith(original_start)
    assert original_trace_path.read_bytes() == original_trace
    events = _events(run_path)
    results = [row for row in events if row.get("event") == "attempt_result"]
    assert [row["attempt_index"] for row in results] == [0, 1]
    assert results[0]["status"] == "interrupted"
    assert results[0]["failure_category"] == "prior_process_termination"
    assert results[0]["simulation_completed"] is None
    assert results[0]["safety_measurements"] is None
    assert results[1]["status"] == "completed"
    assert results[1]["run_seed"] == 81201
    continuation = json.loads(
        (run_path / "continuation_001.json").read_text(encoding="utf-8")
    )
    assert continuation["prior_attempt_log_sha256"] == prior_log_hash
    assert continuation["append_only"] is True
    summary = json.loads(
        (run_path / "summary.json").read_text(encoding="utf-8")
    )
    assert summary["valid_verifications"] == 1


def test_simulator_errors_are_recorded_without_inventing_measurements(tmp_path):
    config = load_config(CONFIG_PATH)
    runner = G2Vv41ExperimentRunner(
        config,
        FakeCarla(error=RuntimeError("offline fake simulator failure")),
        FakeOllama(_responses(3)),
        output_root=tmp_path / "runs",
        experiment_id="simulator-error-run",
    )
    run_path = runner.run(master_seed=803, attempts=1)
    result = next(
        row for row in _events(run_path) if row["event"] == "attempt_result"
    )
    assert result["status"] == "simulation_failed"
    assert result["failure_reason"] == "offline fake simulator failure"
    assert result["simulation_completed"] is None
    assert result["safety_measurements"] is None
    assert result["structured_feedback"]["min_ttc_s"] is None
    assert result["structured_feedback"]["min_distance_m"] is None


def test_runner_rejects_infeasible_selection_before_execution_handoff(
    tmp_path,
    monkeypatch,
):
    config = load_config(CONFIG_PATH)
    invalid = CutInScenario(
        **{
            **_scenario(0),
            "scenario_id": "exact-feasibility-boundary",
            "ego_speed_kmh": 36.0,
            "npc_speed_kmh": 18.0,
            "initial_distance_m": 12.0,
            "cut_in_time_s": 2.0,
        }
    )
    invalid_selection = G2Vv41Selection(
        selected=invalid,
        source="offline-test",
        score=0.5,
        components={},
        critical_potential_evidence={
            "positive_count": 0,
            "negative_count": 0,
            "effective_labeled_sample_count": 0,
        },
        rejected=[],
        ranked=[],
    )

    import src.g2v_v4_1.runner as runner_module

    monkeypatch.setattr(
        runner_module,
        "select_candidate",
        lambda *_args, **_kwargs: invalid_selection,
    )
    handoffs = []

    def unexpected_handoff(*_args, **_kwargs):
        handoffs.append(True)
        raise AssertionError("infeasible scenario reached simulator handoff")

    monkeypatch.setattr(runner_module, "execute_candidate", unexpected_handoff)
    simulator = FakeCarla()
    runner = G2Vv41ExperimentRunner(
        config,
        simulator,
        FakeOllama(_responses(3)),
        output_root=tmp_path / "runs",
        experiment_id="execution-gate-run",
    )
    run_path = runner.run(master_seed=804, attempts=1)
    result = next(
        row for row in _events(run_path) if row["event"] == "attempt_result"
    )
    assert result["status"] == "execution_gate_rejected"
    assert result["pre_execution_feasibility"]["feasible"] is False
    assert simulator.calls == []
    assert handoffs == []


def test_runner_cli_requires_explicit_run_authorization():
    from scripts.run_g2v_v4_1 import main

    with pytest.raises(SystemExit) as error:
        main(["--seed", "1", "--attempts", "1"])
    assert error.value.code == 2


def test_runner_stops_at_valid_completion_target(tmp_path):
    config = load_config(CONFIG_PATH)
    client = FakeOllama(_responses(9))
    simulator = FakeCarla([
        _raw_simulation(completed_maneuver=True),
        _raw_simulation(completed_maneuver=True),
        _raw_simulation(completed_maneuver=True),
    ])
    runner = G2Vv41ExperimentRunner(
        config,
        simulator,
        client,
        output_root=tmp_path / "target-runs",
        experiment_id="target-completion-run",
    )
    run_path = runner.run(
        master_seed=805,
        attempts=12,
        target_completed=3,
    )
    records = [
        row
        for row in _events(run_path)
        if row["event"] == "attempt_result"
    ]
    summary = json.loads(
        (run_path / "summary.json").read_text(encoding="utf-8")
    )
    assert len(records) == 3
    assert summary["status"] == "target_completed_reached"
    assert summary["attempt_results_recorded"] == 3
    assert summary["valid_verifications"] == 3
    assert summary["target_valid_completed_simulations"] == 3


def test_keyboard_interrupt_persists_started_request_and_interrupted_attempt(
    tmp_path,
):
    config = load_config(CONFIG_PATH)

    class InterruptingClient:
        def generate_text(self, _prompt, timeout_seconds=None):
            raise KeyboardInterrupt()

    runner = G2Vv41ExperimentRunner(
        config,
        FakeCarla(),
        InterruptingClient(),
        output_root=tmp_path / "interrupt-runs",
        experiment_id="interrupt-durable-run",
    )
    with pytest.raises(KeyboardInterrupt):
        runner.run(master_seed=806, attempts=12, target_completed=3)

    run_path = tmp_path / "interrupt-runs" / "interrupt-durable-run"
    records = _events(run_path)
    attempt_result = next(
        row for row in records if row.get("event") == "attempt_result"
    )
    trace_path = run_path / attempt_result["generation_trace_path"]
    trace_rows = [
        json.loads(line)
        for line in trace_path.read_text(encoding="utf-8").splitlines()
    ]
    summary = json.loads(
        (run_path / "summary.json").read_text(encoding="utf-8")
    )
    assert attempt_result["status"] == "interrupted"
    assert attempt_result["simulation_completed"] is None
    assert summary["status"] == "interrupted"
    assert summary["valid_verifications"] == 0
    assert any(row["event"] == "request_started" for row in trace_rows)
    assert any(row["event"] == "request_interrupted" for row in trace_rows)
