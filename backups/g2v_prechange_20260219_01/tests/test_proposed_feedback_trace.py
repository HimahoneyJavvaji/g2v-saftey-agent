import json
import shutil
from pathlib import Path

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

    def generate(self, previous=None, verification=None, diagnosis=None, history=None):
        if previous is not None:
            self.feedback_received.append({
                "previous": previous,
                "verification": verification,
                "diagnosis": diagnosis,
            })
        return self.generator.generate()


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