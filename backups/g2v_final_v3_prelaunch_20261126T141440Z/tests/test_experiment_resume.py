import csv
import shutil
from pathlib import Path

from src.config_loader import load_config
from src.experiments import runner as runner_module
from src.experiments.runner import ExperimentRunner
from src.scenario.random_generator import RandomGenerator
from src.scenario.schema import CutInScenario
from src.verification.safety_verifier import SafetyResult


class FakeSimulator:
    def __init__(self):
        self.calls = 0
        self.seeds = []

    def run(self, scenario, seed):
        self.calls += 1
        self.seeds.append(seed)
        return {
            "samples": [
                {
                    "timestamp_s": 0.05,
                    "distance_m": 12.0,
                    "ttc_s": 3.0,
                    "lane_deviation_m": 0.0,
                    "closing_speed_mps": 2.0,
                    "ego_speed_kmh_actual": 40.0,
                    "npc_speed_kmh_actual": 30.0,
                }
            ],
            "collision": False,
            "completed": True,
            "wall_clock_time_s": 0.05,
        }


def test_resume_skips_previously_completed_attempts(tmp_path, monkeypatch):
    config_path = Path(__file__).resolve().parents[1] / "config" / "config.yaml"
    config = load_config(config_path)
    (tmp_path / "config").mkdir()
    shutil.copy2(config_path, tmp_path / "config" / "config.yaml")
    monkeypatch.chdir(tmp_path)

    first = ExperimentRunner(config, experiment_id="resume-test", seed=17)
    first_simulator = FakeSimulator()
    first.simulator = first_simulator
    first.run("random", runs=3, target_completed=2)
    assert first_simulator.calls == 2

    resumed = ExperimentRunner(
        config, experiment_id="resume-test", seed=17, resume=True
    )
    resumed_simulator = FakeSimulator()
    resumed.simulator = resumed_simulator
    resumed.run("random", runs=3, target_completed=2)

    assert resumed_simulator.calls == 0


def test_resume_records_orphaned_attempt_and_continues(tmp_path, monkeypatch):
    config_path = Path(__file__).resolve().parents[1] / "config" / "config.yaml"
    config = load_config(config_path)
    (tmp_path / "config").mkdir()
    shutil.copy2(config_path, tmp_path / "config" / "config.yaml")
    monkeypatch.chdir(tmp_path)

    first = ExperimentRunner(config, experiment_id="interrupted-test", seed=23)
    first._record_attempt_event("random", 0, 100, "started", "generation")

    resumed = ExperimentRunner(
        config, experiment_id="interrupted-test", seed=23, resume=True
    )
    simulator = FakeSimulator()
    resumed.simulator = simulator
    resumed.run("random", runs=2, target_completed=1)

    with (tmp_path / "results" / "raw" / "interrupted-test" / "attempts.csv").open(
        newline="", encoding="utf-8"
    ) as handle:
        statuses = [(row["iteration"], row["status"]) for row in csv.DictReader(handle)]

    assert statuses == [("0", "interrupted"), ("1", "completed")]
    assert simulator.calls == 1


def test_appending_to_older_results_schema_does_not_rewrite_or_misalign_rows(
    tmp_path,
    monkeypatch,
):
    config_path = Path(__file__).resolve().parents[1] / "config" / "config.yaml"
    config = load_config(config_path)
    (tmp_path / "config").mkdir()
    shutil.copy2(config_path, tmp_path / "config" / "config.yaml")
    monkeypatch.chdir(tmp_path)

    runner = ExperimentRunner(config, experiment_id="schema-compat-test", seed=29)
    runner.results_path.write_text(
        "method,scenario_id\nold,existing\n",
        encoding="utf-8",
    )

    class Memory:
        def append(self, _record):
            pass

    runner.memory = Memory()
    scenario = CutInScenario(
        scenario_id="new-run",
        ego_speed_kmh=40,
        npc_speed_kmh=35,
        initial_distance_m=15,
        cut_in_time_s=4,
        traffic_density="low",
        weather="clear",
        simulation_duration_s=15,
    )
    result = SafetyResult(
        True,
        True,
        False,
        None,
        10.0,
        0.0,
        None,
        None,
        "UNKNOWN",
        "none",
    )

    runner._record(
        "random",
        scenario,
        30,
        result,
        1.0,
        False,
        True,
        1,
        samples=[{
            "ego_speed_kmh_actual": 40.0,
            "npc_speed_kmh_actual": 30.0,
        }],
        generation_time_s=0.1,
    )

    with runner.results_path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        assert reader.fieldnames == ["method", "scenario_id"]
        rows = list(reader)
    assert rows == [
        {"method": "old", "scenario_id": "existing"},
        {"method": "random", "scenario_id": "new-run"},
    ]


def _pilot_config_and_working_dir(tmp_path, monkeypatch):
    config_path = (
        Path(__file__).resolve().parents[1]
        / "config"
        / "pilot_g2v_improved.yaml"
    )
    config = load_config(config_path)
    (tmp_path / "config").mkdir()
    shutil.copy2(config_path, tmp_path / "config" / "config.yaml")
    monkeypatch.chdir(tmp_path)
    return config


def test_pilot_attempt_index_five_is_rejected_before_execution(
    tmp_path,
    monkeypatch,
):
    config = _pilot_config_and_working_dir(tmp_path, monkeypatch)
    runner = ExperimentRunner(
        config,
        experiment_id="pilot-ceiling-test",
        seed=9101,
        experiment_role="pilot",
    )
    simulator = FakeSimulator()
    runner.simulator = simulator

    import pytest

    with pytest.raises(ValueError, match="ceiling is 5"):
        runner.run("random", runs=6, target_completed=3)
    assert simulator.calls == 0


def test_resume_rejects_an_existing_attempt_beyond_pilot_ceiling(
    tmp_path,
    monkeypatch,
):
    import pytest

    config = _pilot_config_and_working_dir(tmp_path, monkeypatch)
    first = ExperimentRunner(
        config,
        experiment_id="pilot-resume-ceiling-test",
        seed=9101,
        experiment_role="pilot",
    )
    first._record_attempt("random", 5, 100, "interrupted")
    first._record_attempt_event("random", 5, 100, "started", "simulation")

    resumed = ExperimentRunner(
        config,
        experiment_id="pilot-resume-ceiling-test",
        seed=9101,
        resume=True,
        experiment_role="pilot",
    )
    simulator = FakeSimulator()
    resumed.simulator = simulator

    with pytest.raises(ValueError, match="indices \\[5\\]"):
        resumed.run("random", runs=5, target_completed=3)
    assert simulator.calls == 0


def test_interrupted_pilot_attempt_uses_its_existing_index(
    tmp_path,
    monkeypatch,
):
    config = _pilot_config_and_working_dir(tmp_path, monkeypatch)
    first = ExperimentRunner(
        config,
        experiment_id="pilot-interrupted-ceiling-test",
        seed=9101,
        experiment_role="pilot",
    )
    first._record_attempt_event("random", 4, 12345, "started", "simulation")

    resumed = ExperimentRunner(
        config,
        experiment_id="pilot-interrupted-ceiling-test",
        seed=9101,
        resume=True,
        experiment_role="pilot",
    )
    simulator = FakeSimulator()
    resumed.simulator = simulator
    resumed.run("random", runs=5, target_completed=5)

    with resumed.attempts_path.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    assert {int(row["iteration"]) for row in rows} == {0, 1, 2, 3, 4}
    assert next(row for row in rows if row["iteration"] == "4")["status"] == "interrupted"
    assert simulator.calls == 4


def test_matching_master_seed_and_attempt_index_are_method_invariant(
    tmp_path,
    monkeypatch,
):
    config = _pilot_config_and_working_dir(tmp_path, monkeypatch)

    class FakeLLMGenerator:
        def __init__(self, _client, config, memory=None):
            self.generator = RandomGenerator(config, 81)
            self.last_retry_count = 0
            self.generation_trace = []

        def generate(self, on_trace_update=None, **_kwargs):
            scenario = self.generator.generate()
            self.generation_trace = [{
                "candidate_index": 0,
                "status": "validated",
                "scenario": scenario.model_dump(),
            }]
            if on_trace_update is not None:
                on_trace_update(self.generation_trace)
            return scenario

        def generate_candidates(self, on_trace_update=None, **_kwargs):
            scenario = self.generator.generate()
            trace = [{
                "candidate_index": 0,
                "status": "validated",
                "scenario": scenario.model_dump(),
            }]
            if on_trace_update is not None:
                on_trace_update(trace)
            return [scenario], trace

    monkeypatch.setattr(
        runner_module,
        "LLMGenerator",
        FakeLLMGenerator,
    )
    runner = ExperimentRunner(
        config,
        experiment_id="pilot-common-seed-test",
        seed=9101,
        experiment_role="pilot",
    )
    simulator = FakeSimulator()
    runner.simulator = simulator

    for method in config["experiment"]["methods"]:
        runner.run(method, runs=1, target_completed=1)

    assert len(simulator.seeds) == 6
    assert len(set(simulator.seeds)) == 1