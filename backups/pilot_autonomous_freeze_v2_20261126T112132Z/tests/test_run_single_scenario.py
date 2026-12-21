import json
import sys

import pytest

import scripts.run_single_scenario as run_single_scenario
from src.scenario.schema import CutInScenario
from src.verification.safety_verifier import SafetyResult


def _run_cli(monkeypatch, output_path=None):
    scenario = CutInScenario(**run_single_scenario.DEFAULT)
    config = {
        "carla": {"town": "Town01", "fixed_delta_seconds": 0.05},
        "safety": {
            "critical_ttc_threshold_s": 1.0,
            "near_critical_ttc_threshold_s": 2.0,
        },
    }
    raw = {
        "scenario_id": scenario.scenario_id,
        "simulation_duration_s": 15.0,
        "samples": [
            {
                "timestamp_s": 0.05,
                "distance_m": 4.0,
                "ttc_s": None,
                "legacy_ttc_s": float("inf"),
                "cut_in_ttc_s": None,
                "ttc_status": "insufficient_evidence",
                "ttc_reason": "no_conflict_evidence",
                "bounding_box_clearance_m": None,
                "bounding_box_clearance_status": "insufficient_evidence",
                "ego_location_x": float("nan"),
                "ego_speed_target_kmh": 40.0,
                "ego_speed_actual_kmh": 39.0,
                "npc_speed_target_kmh": 35.0,
                "npc_speed_actual_kmh": 34.0,
                "npc_target_lane_id": 1,
                "npc_lane_transition_status": "not_started",
            }
        ],
        "collision": False,
        "completed": True,
        "wall_clock_time_s": 12.5,
        "collision_timestamp_s": None,
        "collision_timestamp_raw_s": None,
        "simulation_start_timestamp_s": 1000.0,
        "collision_events": [],
    }
    verification = SafetyResult(
        valid=True,
        simulation_completed=True,
        collision=False,
        min_ttc_s=None,
        min_distance_m=4.0,
        max_lane_deviation_m=0.2,
        collision_timestamp_s=None,
        min_ttc_timestamp_s=None,
        risk_level="UNKNOWN",
        primary_issue="none",
        ttc_status="insufficient_evidence",
        ttc_reason="no_conflict_evidence",
        min_bounding_box_clearance_m=None,
        bounding_box_clearance_status="insufficient_evidence",
        lane_transition_status="not_started",
        target_npc_lane_id=1,
        mean_absolute_ego_speed_error_kmh=1.0,
        mean_absolute_npc_speed_error_kmh=1.0,
    )

    class FakeSimulator:
        def __init__(self, _config):
            pass

        def run(self, _scenario, _seed):
            return raw

    monkeypatch.setattr(run_single_scenario, "load_config", lambda: config)
    monkeypatch.setattr(run_single_scenario, "validate_scenario", lambda _payload: scenario)
    monkeypatch.setattr(run_single_scenario, "CarlaSimulator", FakeSimulator)
    monkeypatch.setattr(
        run_single_scenario,
        "verify_samples",
        lambda *_args, **_kwargs: verification,
    )
    argv = ["run_single_scenario.py", "--seed", "9003"]
    if output_path is not None:
        argv.extend(["--output-json", str(output_path)])
    monkeypatch.setattr(sys, "argv", argv)

    run_single_scenario.main()
    return raw, verification, scenario, config


def test_output_json_saves_full_result_and_creates_parent_directories(
    tmp_path,
    monkeypatch,
    capsys,
):
    output_path = tmp_path / "nested" / "details.json"
    raw, verification, scenario, config = _run_cli(monkeypatch, output_path)

    assert output_path.is_file()
    document = json.loads(output_path.read_text(encoding="utf-8"))
    assert document["scenario_id"] == scenario.scenario_id
    assert document["seed"] == 9003
    assert document["scenario_configuration"] == scenario.model_dump(mode="json")
    assert document["effective_configuration"] == config
    assert document["valid"] is True
    assert document["collision"] is False
    assert document["simulation"]["samples"][0]["distance_m"] == 4.0
    assert document["simulation"]["samples"][0]["ttc_status"] == "insufficient_evidence"
    assert document["simulation"]["samples"][0]["ttc_reason"] == "no_conflict_evidence"
    assert document["simulation"]["samples"][0]["bounding_box_clearance_m"] is None
    assert document["simulation"]["samples"][0]["ego_location_x"] is None
    assert document["simulation"]["samples"][0]["legacy_ttc_s"] is None
    assert document["simulation"]["samples"][0]["npc_lane_transition_status"] == "not_started"
    assert document["verification"] == verification.as_dict()
    assert "NaN" not in output_path.read_text(encoding="utf-8")
    assert "Infinity" not in output_path.read_text(encoding="utf-8")

    summary = json.loads(capsys.readouterr().out)
    assert summary == {
        "scenario_id": scenario.scenario_id,
        "valid": True,
        "collision": False,
        "min_ttc_s": None,
        "min_distance_m": 4.0,
        "lane_deviation_m": 0.2,
        "simulation_duration_s": 15.0,
    }


def test_without_output_path_preserves_summary_only_behavior(
    tmp_path,
    monkeypatch,
    capsys,
):
    _run_cli(monkeypatch)
    output = capsys.readouterr().out
    assert json.loads(output)["scenario_id"] == "single-test"
    assert list(tmp_path.iterdir()) == []


def test_output_json_refuses_to_overwrite_existing_file(tmp_path, monkeypatch):
    output_path = tmp_path / "existing.json"
    output_path.write_text('{"original": true}', encoding="utf-8")

    with pytest.raises(FileExistsError):
        _run_cli(monkeypatch, output_path)

    assert output_path.read_text(encoding="utf-8") == '{"original": true}'
