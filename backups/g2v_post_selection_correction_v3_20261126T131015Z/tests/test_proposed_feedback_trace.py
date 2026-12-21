import json
import shutil
from pathlib import Path
from uuid import uuid4

import pytest

from src.config_loader import load_config
from src.experiments import runner as runner_module
from src.experiments.runner import ExperimentRunner
from src.scenario.random_generator import RandomGenerator


class TraceSimulator:
    def run(self, scenario, seed):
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


class TraceLLM:
    feedback_received = []

    def __init__(self, client, config, memory=None):
        self.generator = RandomGenerator(config, 31)
        self.last_retry_count = 0

    def generate_candidates(
        self,
        limit=None,
        previous=None,
        verification=None,
        diagnosis=None,
        history=None,
        on_trace_update=None,
    ):
        if previous is not None:
            self.feedback_received.append({
                "previous": previous,
                "verification": verification,
                "diagnosis": diagnosis,
            })
        scenario = self.generator.generate()
        scenario.ego_speed_kmh = 40.0
        scenario.npc_speed_kmh = 35.0
        scenario.initial_distance_m = 30.0
        scenario.cut_in_time_s = 2.0
        trace = [{
            "candidate_index": 0,
            "status": "validated",
            "scenario": scenario.model_dump(),
        }]
        if on_trace_update is not None:
            on_trace_update(trace)
        return [scenario], trace


class IndependentLLM:
    calls = []

    def __init__(self, _client, config, memory=None):
        self.generator = RandomGenerator(config, 32)
        self.last_retry_count = 0
        self.generation_trace = []

    def generate_candidates(
        self,
        limit=None,
        previous=None,
        verification=None,
        diagnosis=None,
        history=None,
        on_trace_update=None,
    ):
        self.calls.append(
            {
                "previous": previous,
                "verification": verification,
                "diagnosis": diagnosis,
                "history": history,
            }
        )
        candidates = [self.generator.generate() for _ in range(limit or 1)]
        for scenario in candidates:
            scenario.ego_speed_kmh = 40.0
            scenario.npc_speed_kmh = 35.0
            scenario.initial_distance_m = 30.0
            scenario.cut_in_time_s = 2.0
        self.generation_trace = [
            {
                "candidate_index": candidate_index,
                "status": "validated",
                "scenario": scenario.model_dump(),
            }
            for candidate_index, scenario in enumerate(candidates)
        ]
        if on_trace_update is not None:
            on_trace_update(self.generation_trace)
        return candidates, self.generation_trace


class FeasibleBaselineGenerator:
    def __init__(self, config, seed):
        self.generator = RandomGenerator(config, seed)

    def generate(self):
        scenario = self.generator.generate()
        scenario.ego_speed_kmh = 40.0
        scenario.npc_speed_kmh = 35.0
        scenario.initial_distance_m = 30.0
        scenario.cut_in_time_s = 2.0
        scenario.scenario_id = str(uuid4())
        return scenario


class NumericSearchBaseline:
    calls = []

    def __init__(self, config, seed):
        self.generator = FeasibleBaselineGenerator(config, seed)

    def generate(self, previous, numeric_feedback, iteration):
        self.calls.append(
            {
                "previous": previous,
                "numeric_feedback": numeric_feedback,
                "iteration": iteration,
            }
        )
        return self.generator.generate(), {"strategy": "numeric_search"}


class ChatSceneBaseline:
    def __init__(self, config, seed):
        self.generator = FeasibleBaselineGenerator(config, seed)

    def generate(self):
        return self.generator.generate(), {"knowledge_rules": ["safe-spawn-gap"]}


@pytest.mark.parametrize(
    "method",
    ["random", "search_only", "llm_only", "scenic_dsl", "chatscene"],
)
def test_baseline_methods_do_not_receive_g2v_semantic_feedback(
    method,
    tmp_path,
    monkeypatch,
):
    config_path = Path(__file__).resolve().parents[1] / "config" / "config.yaml"
    config = load_config(config_path)
    (tmp_path / "config").mkdir()
    shutil.copy2(config_path, tmp_path / "config" / "config.yaml")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(runner_module, "RandomGenerator", FeasibleBaselineGenerator)
    monkeypatch.setattr(
        runner_module,
        "NumericSearchGenerator",
        NumericSearchBaseline,
    )
    monkeypatch.setattr(
        runner_module,
        "ChatSceneInspiredGenerator",
        ChatSceneBaseline,
    )
    monkeypatch.setattr(runner_module, "LLMGenerator", IndependentLLM)
    monkeypatch.setattr(
        runner_module,
        "OllamaClient",
        lambda *_args, **_kwargs: object(),
    )
    IndependentLLM.calls = []
    NumericSearchBaseline.calls = []

    runner = ExperimentRunner(
        config,
        experiment_id="baseline-feedback-isolation-" + method,
        seed=70,
    )
    runner.simulator = TraceSimulator()
    runner.run(method, runs=2, target_completed=2)

    root = tmp_path / "results" / "raw" / (
        "baseline-feedback-isolation-" + method
    )
    second_attempt = json.loads(
        (
            root
            / "attempt_details"
            / (
                "baseline-feedback-isolation-{}-{}-1.json".format(
                    method,
                    method,
                )
            )
        ).read_text(encoding="utf-8")
    )
    feedback = second_attempt["feedback_used"]

    if method == "search_only":
        assert set(feedback) == {"numeric_verification"}
        assert "diagnosis" not in feedback
        assert any(
            call["numeric_feedback"] is not None
            for call in NumericSearchBaseline.calls
        )
    else:
        assert feedback is None
    if method in {"llm_only", "scenic_dsl"}:
        assert len(IndependentLLM.calls) == 2
        assert all(
            call["previous"] is None
            and call["verification"] is None
            and call["diagnosis"] is None
            and call["history"] is None
            for call in IndependentLLM.calls
        )


def test_proposed_iteration_persists_actual_verification_feedback(tmp_path, monkeypatch):
    config_path = Path(__file__).resolve().parents[1] / "config" / "config.yaml"
    config = load_config(config_path)
    (tmp_path / "config").mkdir()
    shutil.copy2(config_path, tmp_path / "config" / "config.yaml")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(runner_module, "LLMGenerator", TraceLLM)
    TraceLLM.feedback_received = []

    runner = ExperimentRunner(config, experiment_id="feedback-trace-test", seed=31)
    runner.simulator = TraceSimulator()
    runner.run("proposed", runs=2, target_completed=2)

    artifact = json.loads(
        (tmp_path / "results" / "raw" / "feedback-trace-test" /
         "feedback-trace-test-proposed-1.json").read_text(encoding="utf-8")
    )
    feedback = artifact["feedback_used"]

    assert TraceLLM.feedback_received
    assert feedback["verification"]["simulation_completed"] is True
    assert feedback["verification"]["min_ttc_s"] == 3.0
    assert "mutation_guidance" in feedback["diagnosis"]
    assert artifact["simulation_samples"]


def test_independent_llm_receives_no_previous_verification_feedback(
    tmp_path,
    monkeypatch,
):
    config_path = Path(__file__).resolve().parents[1] / "config" / "config.yaml"
    config = load_config(config_path)
    (tmp_path / "config").mkdir()
    shutil.copy2(config_path, tmp_path / "config" / "config.yaml")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(runner_module, "LLMGenerator", IndependentLLM)
    IndependentLLM.calls = []

    runner = ExperimentRunner(config, experiment_id="independent-llm-test", seed=32)
    runner.simulator = TraceSimulator()
    runner.run("llm_only", runs=1)

    artifact = json.loads(
        (tmp_path / "results" / "raw" / "independent-llm-test" /
         "independent-llm-test-llm_only-0.json").read_text(encoding="utf-8")
    )

    assert len(IndependentLLM.calls) == 1
    assert IndependentLLM.calls[0] == {
        "previous": None,
        "verification": None,
        "diagnosis": None,
        "history": None,
    }
    assert artifact["feedback_used"] is None