import csv
import json
import shutil
from pathlib import Path
from types import SimpleNamespace

import pytest

from src.config_loader import load_config
from src.experiments.runner import _filter_feasible_candidates
from src.scenario.feasibility import evaluate_cut_in_feasibility
from src.scenario.schema import CutInScenario


def _scenario(
    scenario_id="scenario",
    ego_speed_kmh=36.0,
    npc_speed_kmh=30.0,
    initial_distance_m=20.0,
    cut_in_time_s=2.0,
):
    return CutInScenario(
        scenario_id=scenario_id,
        ego_speed_kmh=ego_speed_kmh,
        npc_speed_kmh=npc_speed_kmh,
        initial_distance_m=initial_distance_m,
        ego_lane=1,
        npc_lane=2,
        cut_in_time_s=cut_in_time_s,
        traffic_density="low",
        weather="clear",
        simulation_duration_s=12.0,
    )


@pytest.mark.parametrize(
    ("distance", "expected_feasible", "expected_gap"),
    [
        (12.01, True, 2.01),
        (12.0, False, 2.0),
        (11.99, False, 1.99),
    ],
)
def test_joint_gap_rule_is_strictly_greater_than_two_metres(
    distance,
    expected_feasible,
    expected_gap,
):
    scenario = _scenario(
        ego_speed_kmh=36.0,
        npc_speed_kmh=18.0,
        initial_distance_m=distance,
        cut_in_time_s=2.0,
    )

    decision = evaluate_cut_in_feasibility(scenario)

    assert decision["feasible"] is expected_feasible
    assert decision["predicted_gap_at_cut_in_m"] == pytest.approx(expected_gap)
    if not expected_feasible:
        assert decision["rejection_reason"]


@pytest.mark.parametrize(
    "method",
    [
        "random",
        "search_only",
        "llm_only",
        "scenic_dsl",
        "chatscene",
        "proposed",
    ],
)
def test_all_methods_share_the_same_feasibility_decision(method):
    infeasible = _scenario(
        "infeasible",
        ego_speed_kmh=36.0,
        npc_speed_kmh=18.0,
        initial_distance_m=12.0,
        cut_in_time_s=2.0,
    )
    feasible = _scenario("feasible")
    trace = [
        {
            "candidate_index": 0,
            "status": "validated",
            "scenario": infeasible.model_dump(),
        },
        {
            "candidate_index": 1,
            "status": "validated",
            "scenario": feasible.model_dump(),
        },
    ]

    accepted, annotated = _filter_feasible_candidates(
        [infeasible, feasible],
        trace,
        method,
        attempt_index=4,
    )

    assert [scenario.scenario_id for scenario in accepted] == ["feasible"]
    rejected = annotated[0]
    assert rejected["method"] == method
    assert rejected["attempt_index"] == 4
    assert rejected["candidate_index"] == 0
    assert rejected["candidate_proposal_index"] == 0
    assert rejected["predicted_gap_at_cut_in_m"] == pytest.approx(2.0)
    assert rejected["rejection_reason"]
    assert annotated[1]["kinematic_feasible"] is True


class SequenceRandomGenerator:
    def __init__(self, _config, _seed):
        self.scenarios = [
            _scenario("rejected-1", 36.0, 18.0, 12.0, 2.0),
            _scenario("rejected-2", 36.0, 18.0, 11.0, 2.0),
            _scenario("accepted", 36.0, 30.0, 20.0, 2.0),
        ]
        self.calls = 0

    def generate(self):
        scenario = self.scenarios[self.calls]
        self.calls += 1
        return scenario


class RecordingSimulator:
    def __init__(self):
        self.scenarios = []

    def run(self, scenario, _seed):
        self.scenarios.append(scenario)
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


class DeadlineLLM:
    def __init__(self, _client, _config, memory=None):
        self.last_retry_count = 1
        self.generation_trace = []
        self.generation_deadline_seconds = None

    def generate_candidates(
        self,
        limit=None,
        previous=None,
        verification=None,
        diagnosis=None,
        history=None,
        on_trace_update=None,
    ):
        self.generation_trace = [
            {
                "candidate_index": 0,
                "status": "generation_deadline_exceeded",
                "error": "test generation deadline",
            }
        ]
        if on_trace_update is not None:
            on_trace_update(self.generation_trace)
        from src.scenario.llm_generator import GenerationDeadlineExceeded

        raise GenerationDeadlineExceeded(
            "test generation deadline",
            self.generation_trace,
        )


class CandidateBatchLLM:
    def __init__(self, _client, _config, memory=None):
        self.last_retry_count = 0
        self.generation_trace = []
        self.generation_deadline_seconds = None

    def generate_candidates(
        self,
        limit=None,
        previous=None,
        verification=None,
        diagnosis=None,
        history=None,
        on_trace_update=None,
    ):
        candidates = [
            _scenario("llm-rejected-1", 36.0, 18.0, 12.0, 2.0),
            _scenario("llm-rejected-2", 36.0, 18.0, 11.0, 2.0),
            _scenario("llm-accepted", 36.0, 30.0, 20.0, 2.0),
        ][:limit]
        self.generation_trace = [
            {
                "candidate_index": candidate_index,
                "status": "validated",
                "scenario": candidate.model_dump(),
            }
            for candidate_index, candidate in enumerate(candidates)
        ]
        if on_trace_update is not None:
            on_trace_update(self.generation_trace)
        return candidates, self.generation_trace


class SequenceSearchGenerator:
    def __init__(self, _config, _seed):
        self.scenarios = [
            _scenario("search-rejected-1", 36.0, 18.0, 12.0, 2.0),
            _scenario("search-rejected-2", 36.0, 18.0, 11.0, 2.0),
            _scenario("search-accepted", 36.0, 30.0, 20.0, 2.0),
        ]

    def generate(self, _previous, _feedback, iteration):
        return self.scenarios[iteration % 3], {"proposal": iteration}


class SequenceChatSceneGenerator:
    def __init__(self, _config, _seed):
        self.scenarios = [
            _scenario("chat-rejected-1", 36.0, 18.0, 12.0, 2.0),
            _scenario("chat-rejected-2", 36.0, 18.0, 11.0, 2.0),
            _scenario("chat-accepted", 36.0, 30.0, 20.0, 2.0),
        ]
        self.index = 0

    def generate(self):
        scenario = self.scenarios[self.index]
        self.index += 1
        return scenario, {"proposal": self.index - 1}


class CandidateScenicAdapter:
    def __init__(self, _config, _seed):
        pass

    def from_candidate(self, candidate):
        return candidate, {"adapter": "test_adapter"}


@pytest.mark.parametrize(
    "method",
    [
        "random",
        "search_only",
        "llm_only",
        "scenic_dsl",
        "chatscene",
        "proposed",
    ],
)
def test_runner_applies_joint_feasibility_before_carla_for_all_methods(
    method,
    tmp_path,
    monkeypatch,
):
    from src.experiments import runner as runner_module

    config_path = Path(__file__).resolve().parents[1] / "config" / "config.yaml"
    config = load_config(config_path)
    (tmp_path / "config").mkdir()
    shutil.copy2(config_path, tmp_path / "config" / "config.yaml")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        runner_module,
        "RandomGenerator",
        lambda _config, _seed: SequenceRandomGenerator(_config, _seed),
    )
    monkeypatch.setattr(
        runner_module,
        "NumericSearchGenerator",
        SequenceSearchGenerator,
    )
    monkeypatch.setattr(
        runner_module,
        "ChatSceneInspiredGenerator",
        SequenceChatSceneGenerator,
    )
    monkeypatch.setattr(runner_module, "ScenicDslGenerator", CandidateScenicAdapter)
    monkeypatch.setattr(runner_module, "LLMGenerator", CandidateBatchLLM)
    monkeypatch.setattr(
        runner_module,
        "OllamaClient",
        lambda *_args, **_kwargs: object(),
    )
    if method == "proposed":
        monkeypatch.setattr(
            runner_module,
            "select_initial_candidate_batch",
            lambda candidates, *_args: SimpleNamespace(
                selected=candidates[0],
                fallback_used=False,
                as_dict=lambda: {"selected_scenario_id": candidates[0].scenario_id},
            ),
        )

    runner = runner_module.ExperimentRunner(
        config,
        experiment_id="all-method-joint-feasibility-" + method,
        seed=53,
    )
    simulator = RecordingSimulator()
    runner.simulator = simulator
    runner.run(method, runs=1)

    root = tmp_path / "results" / "raw" / (
        "all-method-joint-feasibility-" + method
    )
    detail = json.loads(
        (
            root
            / "attempt_details"
            / (
                "all-method-joint-feasibility-{}-{}-0.json".format(
                    method,
                    method,
                )
            )
        ).read_text(encoding="utf-8")
    )

    assert len(simulator.scenarios) == 1
    assert simulator.scenarios[0].scenario_id.endswith("accepted")
    assert [
        row["status"] for row in detail["candidate_generation"][:2]
    ] == [
        "rejected_joint_kinematic_feasibility",
        "rejected_joint_kinematic_feasibility",
    ]
    assert detail["candidate_generation"][-1]["kinematic_feasible"] is True
    assert detail["generation_policy"]["candidate_proposals_used"] == 3


def test_generation_timeout_is_persisted_as_failure_without_simulation(
    tmp_path,
    monkeypatch,
):
    from src.experiments import runner as runner_module

    config_path = Path(__file__).resolve().parents[1] / "config" / "config.yaml"
    config = load_config(config_path)
    (tmp_path / "config").mkdir()
    shutil.copy2(config_path, tmp_path / "config" / "config.yaml")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(runner_module, "LLMGenerator", DeadlineLLM)
    monkeypatch.setattr(
        runner_module,
        "OllamaClient",
        lambda *_args, **_kwargs: object(),
    )
    runner = runner_module.ExperimentRunner(
        config,
        experiment_id="generation-timeout-persistence",
        seed=52,
    )
    simulator = RecordingSimulator()
    runner.simulator = simulator

    runner.run("llm_only", runs=1)

    root = tmp_path / "results" / "raw" / "generation-timeout-persistence"
    attempt = next(
        csv.DictReader(
            (root / "attempts.csv").open(newline="", encoding="utf-8")
        )
    )
    detail = json.loads(
        (
            root
            / "attempt_details"
            / "generation-timeout-persistence-llm_only-0.json"
        ).read_text(encoding="utf-8")
    )

    assert attempt["failure_category"] == "generation_timeout"
    assert detail["failure"]["category"] == "generation_timeout"
    assert detail["failure"]["traceback"]
    assert detail["candidate_generation"][0]["status"] == (
        "generation_deadline_exceeded"
    )
    assert simulator.scenarios == []


def test_random_proposal_budget_is_bounded_and_rejections_are_persisted(
    tmp_path,
    monkeypatch,
):
    from src.experiments import runner as runner_module

    config_path = Path(__file__).resolve().parents[1] / "config" / "config.yaml"
    config = load_config(config_path)
    (tmp_path / "config").mkdir()
    shutil.copy2(config_path, tmp_path / "config" / "config.yaml")
    monkeypatch.chdir(tmp_path)
    generator = SequenceRandomGenerator(config, 51)
    monkeypatch.setattr(
        runner_module,
        "RandomGenerator",
        lambda _config, _seed: generator,
    )

    runner = runner_module.ExperimentRunner(
        config,
        experiment_id="joint-feasibility-proposal-budget",
        seed=51,
    )
    simulator = RecordingSimulator()
    runner.simulator = simulator
    runner.run("random", runs=1)

    root = tmp_path / "results" / "raw" / "joint-feasibility-proposal-budget"
    detail = json.loads(
        (
            root
            / "attempt_details"
            / "joint-feasibility-proposal-budget-random-0.json"
        ).read_text(encoding="utf-8")
    )
    attempt_rows = list(
        csv.DictReader((root / "attempts.csv").open(newline="", encoding="utf-8"))
    )
    trace = detail["candidate_generation"]

    assert generator.calls == 3
    assert len(simulator.scenarios) == 1
    assert simulator.scenarios[0].scenario_id == "accepted"
    assert len(trace) == 3
    assert [row["candidate_index"] for row in trace] == [0, 1, 2]
    assert all(
        row["status"] == "rejected_joint_kinematic_feasibility"
        for row in trace[:2]
    )
    assert all(row["rejection_reason"] for row in trace[:2])
    assert trace[2]["status"] == "accepted_feasible_candidate"
    assert detail["generation_policy"]["candidate_proposals_used"] == 3
    assert detail["generation_policy"]["max_carla_simulations_per_attempt"] == 1
    assert len(attempt_rows) == 1
