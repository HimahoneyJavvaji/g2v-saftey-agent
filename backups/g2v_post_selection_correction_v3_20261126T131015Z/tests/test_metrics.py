import json
import warnings

import pandas as pd
import pytest
from src.analysis.metrics import diversity, parameter_space_coverage, summarize
from src.analysis.metrics import recompute_run_metrics_from_artifacts
from src.config_loader import load_config


def test_diversity_ignores_metadata_only_weather_and_density():
    config = load_config()
    base = {"ego_speed_kmh": 40, "npc_speed_kmh": 30, "initial_distance_m": 20, "cut_in_time_s": 4, "simulation_duration_s": 15, "weather": "clear", "traffic_density": "low"}
    other = dict(base, weather="wet", traffic_density="high")
    frame = pd.DataFrame([base, other])
    assert diversity(frame, config) == 0.0


def test_parameter_space_coverage_uses_variable_frozen_ranges_only():
    config = load_config()
    frame = pd.DataFrame([
        {
            "ego_speed_kmh": 20,
            "npc_speed_kmh": 15,
            "initial_distance_m": 5,
            "cut_in_time_s": 2,
            "simulation_duration_s": 15,
        },
        {
            "ego_speed_kmh": 40,
            "npc_speed_kmh": 60,
            "initial_distance_m": 40,
            "cut_in_time_s": 8,
            "simulation_duration_s": 15,
        },
    ])

    coverage = parameter_space_coverage(frame, config)

    assert coverage["ego_speed_kmh_range_coverage_pct"] == 50.0
    assert coverage["npc_speed_kmh_range_coverage_pct"] == 100.0
    assert "simulation_duration_s_range_coverage_pct" not in coverage
    assert coverage["parameter_space_coverage_pct"] == 87.5


def test_summary_separates_completion_from_validity():
    config = load_config()
    frame = pd.DataFrame([{"method":"fgbm", "valid":True, "collision":False, "risk_level":"NON_CRITICAL", "min_ttc_s":3.0, "min_distance_m":10.0, "duplicate_flag":False, "ego_speed_kmh":40, "npc_speed_kmh":30, "initial_distance_m":20, "cut_in_time_s":4, "simulation_duration_s":15, "wall_clock_time_s":2.0}])
    attempts = pd.DataFrame([
        {"method":"fgbm", "status":"completed", "fallback_used":False},
        {"method":"fgbm", "status":"simulation_failed", "fallback_used":True},
    ])
    row = summarize(frame, config, attempts).iloc[0]
    assert row["completion_rate_pct"] == 50.0
    assert row["validity_among_completed_pct"] == 100.0
    assert row["fallback_use_rate_pct"] == 50.0


def test_summary_does_not_count_incomplete_result_as_completed():
    config = load_config()
    row_data = {
        "method": "random", "collision": False, "risk_level": "NON_CRITICAL",
        "min_ttc_s": 3.0, "min_distance_m": 10.0, "duplicate_flag": False,
        "ego_speed_kmh": 40, "npc_speed_kmh": 30, "initial_distance_m": 20,
        "cut_in_time_s": 4, "simulation_duration_s": 15, "wall_clock_time_s": 2.0,
    }
    frame = pd.DataFrame([
        dict(row_data, valid=True, simulation_completed=True),
        dict(row_data, valid=False, simulation_completed=False),
    ])
    attempts = pd.DataFrame([
        {"method": "random", "status": "completed"},
        {"method": "random", "status": "completed"},
    ])

    row = summarize(frame, config, attempts).iloc[0]

    assert row["completed_simulations"] == 1
    assert row["completion_rate_pct"] == 50.0
    assert row["invalid_scenarios"] == 0


def test_summary_keeps_missing_ttc_missing_without_numeric_warning():
    config = load_config()
    frame = pd.DataFrame([{
        "method": "search_only", "valid": True, "simulation_completed": True,
        "collision": False, "risk_level": "NON_CRITICAL", "min_ttc_s": float("nan"),
        "min_distance_m": 12.0, "duplicate_flag": False, "ego_speed_kmh": 40,
        "npc_speed_kmh": 30, "initial_distance_m": 20, "cut_in_time_s": 4,
        "simulation_duration_s": 15, "wall_clock_time_s": 2.0,
    }])

    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)
        row = summarize(frame, config).iloc[0]

    assert pd.isna(row["mean_min_ttc_s"])
    assert pd.isna(row["median_min_ttc_s"])
    assert row["finite_min_ttc_count"] == 0


def test_summary_aggregates_cut_in_ttc_separately_from_projected_ttc():
    config = load_config()
    common = {
        "method": "proposed",
        "valid": True,
        "simulation_completed": True,
        "collision": False,
        "risk_level": "NON_CRITICAL",
        "min_distance_m": 10.0,
        "duplicate_flag": False,
        "ego_speed_kmh": 40,
        "npc_speed_kmh": 30,
        "initial_distance_m": 20,
        "cut_in_time_s": 4,
        "simulation_duration_s": 15,
        "wall_clock_time_s": 2.0,
    }
    frame = pd.DataFrame([
        dict(common, min_ttc_s=2.0, min_cut_in_ttc_s=0.8),
        dict(common, min_ttc_s=4.0, min_cut_in_ttc_s=1.2),
    ])

    row = summarize(frame, config).iloc[0]

    assert row["mean_min_ttc_s"] == 3.0
    assert row["mean_min_cut_in_ttc_s"] == 1.0
    assert row["finite_min_cut_in_ttc_count"] == 2


def test_critical_discovery_uses_frozen_measurement_definition():
    config = load_config()
    common = {
        "method": "proposed", "valid": True, "simulation_completed": True,
        "min_ttc_s": 3.0, "min_distance_m": 12.0, "duplicate_flag": False,
        "ego_speed_kmh": 40, "npc_speed_kmh": 30, "initial_distance_m": 20,
        "cut_in_time_s": 4, "simulation_duration_s": 15, "wall_clock_time_s": 2.0,
    }
    frame = pd.DataFrame([
        dict(common, collision=True, risk_level="NON_CRITICAL"),
        dict(common, collision=False, risk_level="CRITICAL"),
    ])

    row = summarize(frame, config).iloc[0]

    assert row["critical_scenarios"] == 1
    assert row["critical_scenario_rate_pct"] == 50.0


def test_summary_reports_component_safety_rates_separately():
    config = load_config()
    frame = pd.DataFrame([
        {
            "method": "proposed", "valid": True, "simulation_completed": True,
            "collision": True, "risk_level": "CRITICAL", "min_ttc_s": 0.5,
            "min_distance_m": 3.0, "duplicate_flag": False,
            "ego_speed_kmh": 40, "npc_speed_kmh": 30,
            "initial_distance_m": 20, "cut_in_time_s": 4,
            "simulation_duration_s": 15, "wall_clock_time_s": 2.0,
        },
        {
            "method": "proposed", "valid": True, "simulation_completed": True,
            "collision": False, "risk_level": "NON_CRITICAL", "min_ttc_s": 3.0,
            "min_distance_m": 12.0, "duplicate_flag": False,
            "ego_speed_kmh": 50, "npc_speed_kmh": 40,
            "initial_distance_m": 25, "cut_in_time_s": 5,
            "simulation_duration_s": 15, "wall_clock_time_s": 2.0,
        },
    ])
    row = summarize(frame, config).iloc[0]
    assert row["collision_rate_pct"] == 50.0
    assert row["ttc_critical_event_rate_pct"] == 50.0
    assert row["minimum_distance_violation_rate_pct"] == 50.0
    assert row["safety_violation_rate_pct"] == 50.0


def _run_result(run_id, collision, callback_count, min_ttc_s, min_distance_m):
    return {
        "run_id": run_id,
        "method": "proposed",
        "valid": True,
        "simulation_completed": True,
        "collision": collision,
        "collision_callback_count": callback_count,
        "risk_level": "CRITICAL" if collision else "NON_CRITICAL",
        "min_ttc_s": min_ttc_s,
        "min_cut_in_ttc_s": min_ttc_s,
        "min_distance_m": min_distance_m,
        "min_bounding_box_clearance_m": min_distance_m,
        "duplicate_flag": False,
        "ego_speed_kmh": 40,
        "npc_speed_kmh": 30,
        "initial_distance_m": 20,
        "cut_in_time_s": 4,
        "simulation_duration_s": 15,
        "wall_clock_time_s": 2.0,
    }


def test_summary_counts_unique_collision_runs_and_separates_callbacks():
    config = load_config()
    collision_run = _run_result("proposed-1", True, 171, 2.0, 8.0)
    frame = pd.DataFrame([
        collision_run,
        dict(collision_run),
        _run_result("proposed-2", False, 0, 3.0, 12.0),
    ])

    row = summarize(frame, config).iloc[0]

    assert row["completed_simulations"] == 2
    assert row["collision_run_count"] == 1
    assert row["valid_collision_run_count"] == 1
    assert row["collision_rate_pct"] == 50.0
    assert row["collision_callback_count"] == 171
    assert bool(row["collision_callback_count_complete"])
    assert pd.isna(row["collision_episode_count"])
    assert row["collision_episode_count_status"] == (
        "not_calculated_no_episode_grouping_rule"
    )


def test_conflicting_rows_with_same_run_id_are_reported_not_dropped():
    config = load_config()
    first = _run_result("duplicate-run", True, 3, 2.0, 8.0)
    conflicting = dict(first, min_ttc_s=1.0)

    with pytest.raises(ValueError, match="duplicate-run.*min_ttc_s"):
        summarize(pd.DataFrame([first, conflicting]), config)


def test_artifact_recomputation_uses_only_samples_before_first_collision(tmp_path):
    run_id = "artifact-run"
    artifact = {
        "verification": {
            "collision": True,
            "collision_timestamp_s": 1.0,
            "collision_events": [
                {"timestamp_run_relative_s": 1.0},
                {"timestamp_run_relative_s": 1.05},
            ],
        },
        "simulation_samples": [
            {
                "timestamp_s": 0.5,
                "ttc_s": 3.0,
                "cut_in_ttc_s": 1.2,
                "distance_m": 10.0,
                "bounding_box_clearance_m": 0.4,
                "ttc_metric": "projected_longitudinal_ttc_s",
            },
            {
                "timestamp_s": 0.9,
                "ttc_s": 2.0,
                "cut_in_ttc_s": 0.8,
                "distance_m": 8.0,
                "bounding_box_clearance_m": 0.2,
                "ttc_metric": "projected_longitudinal_ttc_s",
                "ego_speed_kmh_actual": 36.0,
            },
            {
                "timestamp_s": 1.0,
                "ttc_s": 0.0,
                "cut_in_ttc_s": 0.0,
                "distance_m": 0.1,
                "bounding_box_clearance_m": 0.0,
            },
        ],
    }
    (tmp_path / (run_id + ".json")).write_text(
        json.dumps(artifact),
        encoding="utf-8",
    )
    frame = pd.DataFrame([
        _run_result(run_id, True, None, 0.0, 0.1),
    ])

    recomputed = recompute_run_metrics_from_artifacts(frame, tmp_path)
    row = recomputed.iloc[0]

    assert frame.iloc[0]["min_ttc_s"] == 0.0
    assert row["min_ttc_s"] == 2.0
    assert row["min_ttc_timestamp_s"] == 0.9
    assert row["min_cut_in_ttc_s"] == 0.8
    assert row["min_distance_m"] == 8.0
    assert row["min_bounding_box_clearance_m"] == 0.2
    assert row["collision_callback_count"] == 2


def test_artifact_recomputation_uses_full_trace_without_collision(tmp_path):
    run_id = "noncollision-artifact"
    artifact = {
        "verification": {"collision": False, "collision_events": []},
        "simulation_samples": [
            {
                "timestamp_s": 0.5,
                "ttc_s": 3.0,
                "cut_in_ttc_s": 2.0,
                "distance_m": 10.0,
                "bounding_box_clearance_m": 0.5,
            },
            {
                "timestamp_s": 1.0,
                "ttc_s": 1.0,
                "cut_in_ttc_s": 0.5,
                "distance_m": 4.0,
                "bounding_box_clearance_m": 0.1,
            },
        ],
    }
    (tmp_path / (run_id + ".json")).write_text(
        json.dumps(artifact),
        encoding="utf-8",
    )
    frame = pd.DataFrame([
        _run_result(run_id, False, 0, 9.0, 20.0),
    ])

    row = recompute_run_metrics_from_artifacts(frame, tmp_path).iloc[0]

    assert row["min_ttc_s"] == 1.0
    assert row["min_cut_in_ttc_s"] == 0.5
    assert row["min_distance_m"] == 4.0
    assert row["min_bounding_box_clearance_m"] == 0.1
    assert row["collision_callback_count"] == 0


def test_legacy_collision_timestamp_without_callback_record_is_not_assumed_confirmed(
    tmp_path,
    caplog,
):
    run_id = "legacy-collision-artifact"
    artifact = {
        "verification": {
            "collision": True,
            "collision_timestamp_s": 1.0,
        },
        "simulation_samples": [
            {
                "timestamp_s": 0.5,
                "ttc_s": 3.0,
                "cut_in_ttc_s": 2.0,
                "distance_m": 10.0,
                "bounding_box_clearance_m": 0.5,
            }
        ],
    }
    (tmp_path / (run_id + ".json")).write_text(
        json.dumps(artifact),
        encoding="utf-8",
    )
    frame = pd.DataFrame([
        _run_result(run_id, True, None, 2.0, 10.0),
    ])

    row = recompute_run_metrics_from_artifacts(frame, tmp_path).iloc[0]

    assert pd.isna(row["min_ttc_s"])
    assert pd.isna(row["min_distance_m"])
    assert "collision timestamp unavailable" in caplog.text
