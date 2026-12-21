import pandas as pd

from src.analysis.statistics import (
    METRICS,
    compare_seed_metrics,
    seed_level_metrics,
)
from src.config_loader import load_config


def test_paired_seed_comparison_reports_effect_interval_and_adjusted_p():
    rows = []
    for seed in range(5):
        proposed = {"master_seed": str(seed), "method": "proposed"}
        baseline = {"master_seed": str(seed), "method": "random"}
        for metric in METRICS:
            proposed[metric] = float(seed + 2)
            baseline[metric] = float(seed + 1)
        rows.extend([proposed, baseline])

    comparison = compare_seed_metrics(pd.DataFrame(rows), baselines=["random"])
    critical_rate = comparison[comparison.metric == "critical_scenario_rate_pct"].iloc[0]

    assert critical_rate.n_paired_seeds == 5
    assert critical_rate.status == "paired_seed_level_exploratory"
    assert critical_rate.p_value == 0.0625
    assert critical_rate.p_value_holm_within_metric == 0.0625
    assert critical_rate.paired_rank_biserial_effect == 1.0
    assert critical_rate.paired_difference_ci_95_low > 0.0


def test_comparison_marks_single_seed_as_insufficient():
    rows = []
    for method in ("proposed", "random"):
        row = {"master_seed": "42", "method": method}
        row.update({metric: 1.0 for metric in METRICS})
        rows.append(row)

    comparison = compare_seed_metrics(pd.DataFrame(rows), baselines=["random"])

    assert set(comparison.status) == {"insufficient_independent_seeds"}
    assert comparison.p_value.isna().all()


def test_paired_signed_rank_uses_exact_tie_aware_sign_enumeration():
    differences = [1.0, 1.0, 1.0, -1.0, 0.0]
    rows = []
    for seed, difference in enumerate(differences):
        proposed = {"master_seed": str(seed), "method": "proposed"}
        baseline = {"master_seed": str(seed), "method": "random"}
        for metric in METRICS:
            proposed[metric] = difference
            baseline[metric] = 0.0
        rows.extend([proposed, baseline])

    comparison = compare_seed_metrics(pd.DataFrame(rows), baselines=["random"])

    assert comparison.iloc[0].p_value == 0.625


def test_seed_aggregation_keeps_cut_in_ttc_separate_from_projected_ttc():
    config = load_config()
    common = {
        "master_seed": 4101,
        "method": "proposed",
        "simulation_completed": True,
        "valid": True,
        "collision": False,
        "risk_level": "NON_CRITICAL",
        "min_distance_m": 10.0,
        "ego_speed_kmh": 40.0,
        "npc_speed_kmh": 30.0,
        "initial_distance_m": 20.0,
        "cut_in_time_s": 4.0,
        "simulation_duration_s": 15.0,
        "wall_clock_time_s": 1.0,
        "duplicate_flag": False,
    }
    frame = pd.DataFrame([
        dict(common, min_ttc_s=2.0, min_cut_in_ttc_s=0.5),
        dict(common, min_ttc_s=4.0, min_cut_in_ttc_s=1.5),
    ])

    seed_row = seed_level_metrics(frame, config).iloc[0]

    assert seed_row["mean_min_ttc_s"] == 3.0
    assert seed_row["mean_min_cut_in_ttc_s"] == 1.0
    assert seed_row["finite_min_cut_in_ttc_count"] == 2


def test_seed_aggregation_deduplicates_run_ids_and_reports_callback_counts():
    config = load_config()
    row = {
        "run_id": "seed-run-1",
        "master_seed": 4101,
        "method": "proposed",
        "simulation_completed": True,
        "valid": True,
        "collision": True,
        "collision_callback_count": 171,
        "risk_level": "CRITICAL",
        "min_ttc_s": 2.0,
        "min_cut_in_ttc_s": 1.0,
        "min_distance_m": 8.0,
        "ego_speed_kmh": 40.0,
        "npc_speed_kmh": 30.0,
        "initial_distance_m": 20.0,
        "cut_in_time_s": 4.0,
        "simulation_duration_s": 15.0,
        "wall_clock_time_s": 1.0,
        "duplicate_flag": False,
    }

    seed_row = seed_level_metrics(
        pd.DataFrame([row, dict(row)]),
        config,
    ).iloc[0]

    assert seed_row["completed_simulations"] == 1
    assert seed_row["collision_run_count"] == 1
    assert seed_row["collision_callback_count"] == 171
    assert bool(seed_row["collision_callback_count_complete"])
    assert pd.isna(seed_row["collision_episode_count"])