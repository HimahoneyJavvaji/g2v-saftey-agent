"""Combine frozen independent-seed experiments into publication artifacts."""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path
from typing import Any, Dict, List

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.analysis.metrics import recompute_run_metrics_from_artifacts, summarize
from src.analysis.metrics import parameter_space_coverage
from src.analysis.plots import make_publication_plots, make_scenario_distribution_plots
from src.analysis.statistics import compare_seed_metrics, seed_level_metrics, summarize_seed_metrics
from src.config_loader import load_config

METHODS = ["random", "search_only", "llm_only", "scenic_dsl", "chatscene", "proposed"]
PRIMARY_METRICS = [
    "critical_scenario_rate_pct", "collision_rate_pct", "mean_min_ttc_s",
    "mean_min_cut_in_ttc_s",
    "mean_min_distance_m", "redundancy_rate_pct", "mean_pairwise_effective_parameter_distance",
    "scenario_validity_rate_pct", "completion_rate_pct", "total_experiment_runtime_s",
]
ATTEMPT_METRICS = [
    "attempts", "completed_simulations", "failed_simulations", "invalid_scenarios",
    "unique_scenario_count", "total_experiment_runtime_s",
]


def markdown_table(frame: pd.DataFrame, columns: List[str], labels: Dict[str, str]) -> str:
    header = "| " + " | ".join(labels[column] for column in columns) + " |"
    separator = "| " + " | ".join("---" for _ in columns) + " |"
    rows = [header, separator]
    for _, row in frame.iterrows():
        values = []
        for column in columns:
            value = row[column]
            if pd.isna(value):
                values.append("NA")
            elif isinstance(value, float):
                values.append(f"{value:.3f}")
            else:
                values.append(str(value))
        rows.append("| " + " | ".join(values) + " |")
    return "\n".join(rows)


def build_parameter_coverage(
    frame: pd.DataFrame, config: Dict[str, Any]
) -> pd.DataFrame:
    rows = []
    for (seed, method), group in frame.groupby(["master_seed", "method"], sort=True):
        valid = group[
            group["simulation_completed"].map(
                lambda value: str(value).strip().lower() in {"true", "1"}
            )
            & group["valid"].map(
                lambda value: str(value).strip().lower() in {"true", "1"}
            )
        ]
        rows.append({
            "master_seed": seed,
            "method": method,
            "valid_sample_count": len(valid),
            "unique_effective_parameter_vectors": len(valid[[
                "ego_speed_kmh", "npc_speed_kmh", "initial_distance_m",
                "cut_in_time_s", "simulation_duration_s",
            ]].drop_duplicates()),
            **parameter_space_coverage(valid, config),
        })
    return pd.DataFrame(rows)


def build_feedback_metrics(
    frame: pd.DataFrame, config: Dict[str, Any]
) -> pd.DataFrame:
    rows = []
    bool_value = lambda value: value is True or str(value).strip().lower() in {"true", "1"}
    for (seed, method), group in frame.groupby(["master_seed", "method"], sort=True):
        feedback_steps = 0
        adherent_steps = 0
        valid_followups = 0
        critical_followups = 0
        fallback_steps = 0
        if method == "proposed":
            for _, result_row in group.sort_values("iteration").iterrows():
                if int(result_row["iteration"]) == 0:
                    continue
                artifact_path = (
                    Path("results/raw")
                    / str(result_row["experiment_id"])
                    / (str(result_row["run_id"]) + ".json")
                )
                if not artifact_path.is_file():
                    raise SystemExit(f"Missing feedback result artifact: {artifact_path}")
                artifact = json.loads(artifact_path.read_text(encoding="utf-8"))
                feedback = artifact.get("feedback_used")
                guidance = (
                    feedback.get("diagnosis", {}).get("mutation_guidance")
                    if isinstance(feedback, dict) else None
                )
                if not isinstance(guidance, dict):
                    raise SystemExit(
                        f"Missing verification-guided mutation provenance: {artifact_path}"
                    )
                field = guidance.get("dimension")
                direction = guidance.get("direction")
                previous = feedback.get("previous_scenario", {})
                scenario = artifact.get("scenario", {})
                if (
                    field not in previous or field not in scenario
                    or direction not in {"increase", "decrease"}
                ):
                    raise SystemExit(f"Invalid mutation guidance provenance: {artifact_path}")
                try:
                    old_value = float(previous[field])
                    new_value = float(scenario[field])
                except (TypeError, ValueError):
                    raise SystemExit(f"Non-numeric guided parameter in {artifact_path}")
                feedback_steps += 1
                adherent_steps += int(
                    new_value > old_value if direction == "increase"
                    else new_value < old_value
                )
                verification = artifact.get("verification", {})
                if bool_value(verification.get("simulation_completed")) and bool_value(verification.get("valid")):
                    valid_followups += 1
                    ttc = pd.to_numeric(
                        pd.Series([verification.get("min_ttc_s")]), errors="coerce"
                    ).iloc[0]
                    critical_followups += int(
                        bool_value(verification.get("collision"))
                        or (
                            pd.notna(ttc)
                            and float(ttc)
                            < float(config["safety"]["critical_ttc_threshold_s"])
                        )
                    )
                fallback_steps += int(bool_value(result_row.get("fallback_used", False)))
        rows.append({
            "master_seed": seed,
            "method": method,
            "feedback_conditioned_steps": feedback_steps,
            "guidance_adherent_steps": adherent_steps,
            "guidance_adherence_pct": (
                100.0 * adherent_steps / feedback_steps if feedback_steps else float("nan")
            ),
            "valid_feedback_followups": valid_followups,
            "critical_feedback_followups": critical_followups,
            "critical_rate_after_feedback_pct": (
                100.0 * critical_followups / valid_followups if valid_followups else float("nan")
            ),
            "fallback_steps": fallback_steps,
            "fallback_rate_among_feedback_steps_pct": (
                100.0 * fallback_steps / feedback_steps if feedback_steps else float("nan")
            ),
        })
    return pd.DataFrame(rows)


def markdown_number(value: object, digits: int = 3) -> str:
    if pd.isna(value):
        return "NA"
    if isinstance(value, (float, int)):
        return f"{value:.{digits}f}"
    return str(value)


def validate_yaml_matches_protocol(
    config: Dict[str, Any], protocol: Dict[str, Any]
) -> None:
    if protocol.get("methods") != METHODS:
        raise SystemExit("Frozen protocol methods do not match the active six-method analysis")
    carla_pairs = {
        "host": "host",
        "port": "rpc_port",
        "town": "map",
        "fixed_delta_seconds": "fixed_delta_seconds",
        "ego_blueprint": "ego_blueprint",
        "npc_blueprint": "npc_blueprint",
    }
    for yaml_key, protocol_key in carla_pairs.items():
        if config["carla"][yaml_key] != protocol["carla"][protocol_key]:
            raise SystemExit(
                f"Working YAML CARLA setting {yaml_key} differs from frozen JSON"
            )
    scenario = config["scenario"]
    frozen_scenario = protocol["scenario"]
    if scenario["bounds"] != frozen_scenario["bounds"]:
        raise SystemExit("Working YAML scenario bounds differ from frozen JSON")
    if scenario["ego_lane"] != frozen_scenario["ego_lane"] or scenario["npc_lane"] != frozen_scenario["npc_lane"]:
        raise SystemExit("Working YAML lanes differ from frozen JSON")
    if scenario["weather"] != frozen_scenario["weather_values"]:
        raise SystemExit("Working YAML weather values differ from frozen JSON")
    if scenario["traffic_density"] != frozen_scenario["traffic_density_values"]:
        raise SystemExit("Working YAML traffic-density values differ from frozen JSON")
    safety_pairs = {
        "critical_ttc_threshold_s": "critical_ttc_threshold_s",
        "near_critical_ttc_threshold_s": "near_critical_ttc_threshold_s",
        "small_distance_threshold_m": "small_distance_threshold_m",
        "ttc_lateral_corridor_m": "ttc_lateral_corridor_m",
        "high_closing_speed_threshold_mps": "high_closing_speed_threshold_mps",
        "similarity_threshold": "scenario_memory_similarity_threshold",
    }
    for yaml_key, protocol_key in safety_pairs.items():
        if config["safety"][yaml_key] != protocol["safety"][protocol_key]:
            raise SystemExit(
                f"Working YAML safety setting {yaml_key} differs from frozen JSON"
            )
    if config["ollama"]["model"] != protocol["environment"]["ollama_model"]:
        raise SystemExit("Working YAML Ollama model differs from frozen JSON")
    if int(config["experiment"]["default_runs"]) != int(protocol["budget"]["maximum_attempts_per_method_per_seed"]):
        raise SystemExit("Working YAML default attempt budget differs from frozen JSON")


def completion_shortfall_table(
    frame: pd.DataFrame,
    attempts: pd.DataFrame,
    master_seeds: List[int],
    target: int,
    max_attempts: int,
) -> pd.DataFrame:
    columns = [
        "master_seed",
        "method",
        "valid_completed_simulations",
        "target",
        "shortfall",
        "attempts",
        "attempt_ceiling_reached",
    ]
    rows = []
    for seed in sorted(master_seeds):
        for method in METHODS:
            results = frame[
                (frame["master_seed"] == seed) & (frame["method"] == method)
            ]
            completed = results["simulation_completed"].map(
                lambda value: str(value).strip().lower() in {"true", "1"}
            )
            valid = results["valid"].map(
                lambda value: str(value).strip().lower() in {"true", "1"}
            )
            valid_count = int((completed & valid).sum())
            attempt_group = attempts[
                (attempts["master_seed"] == seed) & (attempts["method"] == method)
            ]
            attempt_count = int(attempt_group["iteration"].nunique())
            if valid_count < target:
                rows.append({
                    "master_seed": seed,
                    "method": method,
                    "valid_completed_simulations": valid_count,
                    "target": target,
                    "shortfall": target - valid_count,
                    "attempts": attempt_count,
                    "attempt_ceiling_reached": attempt_count >= max_attempts,
                })
    return pd.DataFrame(rows, columns=columns)


def build_final_report(
    output: Path,
    frame: pd.DataFrame,
    attempts: pd.DataFrame,
    summary: pd.DataFrame,
    seed_metrics: pd.DataFrame,
    seed_summary: pd.DataFrame,
    comparisons: pd.DataFrame,
    coverage: pd.DataFrame,
    feedback: pd.DataFrame,
    experiment_ids: List[str],
    master_seeds: List[int],
    target: int,
    max_attempts: int,
    completion_shortfalls: pd.DataFrame,
) -> str:
    expected_valid_completed = target * len(METHODS) * len(master_seeds)
    completed_mask = frame["simulation_completed"].map(
        lambda value: str(value).strip().lower() in {"true", "1"}
    )
    valid_mask = frame["valid"].map(
        lambda value: str(value).strip().lower() in {"true", "1"}
    )
    actual_valid_completed = int((completed_mask & valid_mask).sum())
    report_metrics = [
        ("critical_scenario_rate_pct", "Critical discovery (%)"),
        ("collision_rate_pct", "Collision (%)"),
        ("safety_violation_rate_pct", "Safety violation (%)"),
        ("near_critical_rate_pct", "Near-critical (%)"),
        ("mean_min_ttc_s", "Mean finite min TTC (s)"),
        ("mean_min_cut_in_ttc_s", "Mean cut-in predicted TTC (s)"),
        ("mean_min_distance_m", "Mean min distance (m)"),
        ("redundancy_rate_pct", "Redundancy (%)"),
        ("invalid_scenario_rate_pct", "Invalid attempts (%)"),
        ("parameter_space_diversity", "Diversity (normalized L1)"),
        ("parameter_space_coverage_pct", "Marginal range coverage (%)"),
        ("scenario_validity_rate_pct", "Validity among CARLA-completed (%)"),
        ("carla_simulation_completion_rate_pct", "CARLA completion (%)"),
        ("simulation_completion_rate_pct", "Valid completion (%)"),
        ("average_generation_time_s", "Generation time (s/attempt)"),
        ("average_simulation_runtime_s", "CARLA time (s/run)"),
        ("llm_retry_rate_pct", "LLM retry rate (%)"),
        ("fallback_use_rate_pct", "Fallback use (%)"),
    ]
    method_rows = []
    for method in METHODS:
        selected = seed_summary[seed_summary["method"] == method].set_index("metric")
        row = {"method": method}
        for metric, label in report_metrics:
            if metric not in selected.index:
                row[label] = "NA"
                continue
            statistic = selected.loc[metric]
            row[label] = (
                f"{markdown_number(statistic['mean'])} "
                f"[{markdown_number(statistic['ci_95_low'])}, "
                f"{markdown_number(statistic['ci_95_high'])}]"
            )
        method_rows.append(row)
    method_table = pd.DataFrame(method_rows)
    method_table.to_csv(output / "processed" / "method_seed_summary.csv", index=False)

    sample_columns = [
        "method", "attempts", "completed_simulations", "valid_completed_simulations",
        "collision_run_count", "collision_callback_count",
        "collision_callback_count_observed",
        "collision_callback_count_known_runs",
        "collision_callback_count_complete",
        "collision_episode_count", "collision_episode_count_status",
        "failed_simulations", "invalid_scenarios", "invalid_scenario_rate_pct",
        "finite_min_ttc_count", "safety_violation_count", "safety_violation_rate_pct",
        "finite_min_cut_in_ttc_count",
        "near_critical_rate_pct", "unique_scenario_count", "llm_retry_count",
        "llm_retry_rate_pct", "fallback_use_rate_pct",
        "mean_abs_ego_speed_tracking_error_kmh", "mean_abs_npc_speed_tracking_error_kmh",
        "simulation_time_per_critical_scenario_s", "total_experiment_runtime_s",
    ]
    sample_table = summary[sample_columns].copy()

    coverage_columns = [
        column for column in coverage.columns
        if column.endswith("_range_coverage_pct")
    ]
    coverage_table = coverage.groupby("method", sort=False)[coverage_columns].mean().reset_index()

    feedback_rows = []
    for method, group in feedback.groupby("method", sort=False):
        steps = int(group["feedback_conditioned_steps"].sum())
        adherent = int(group["guidance_adherent_steps"].sum())
        followups = int(group["valid_feedback_followups"].sum())
        critical = int(group["critical_feedback_followups"].sum())
        fallbacks = int(group["fallback_steps"].sum())
        feedback_rows.append({
            "method": method,
            "feedback_steps": steps,
            "adherent_steps": adherent,
            "guidance_adherence_pct": 100.0 * adherent / steps if steps else float("nan"),
            "valid_feedback_followups": followups,
            "critical_feedback_followups": critical,
            "critical_rate_after_feedback_pct": 100.0 * critical / followups if followups else float("nan"),
            "fallback_steps": fallbacks,
            "fallback_rate_among_feedback_steps_pct": 100.0 * fallbacks / steps if steps else float("nan"),
        })
    feedback_table = pd.DataFrame(feedback_rows)

    critical_summary = seed_summary[
        seed_summary["metric"] == "critical_scenario_rate_pct"
    ].set_index("method")["mean"].dropna()
    if critical_summary.empty:
        highest_discovery = "unavailable"
        highest_rate = float("nan")
    else:
        highest_discovery = str(critical_summary.idxmax())
        highest_rate = float(critical_summary.max())

    generation_times = pd.to_numeric(
        attempts["generation_time_s"], errors="coerce"
    )
    generation_outlier_note = ""
    proposed_generation = generation_times[attempts["method"] == "proposed"].dropna()
    if not generation_times.dropna().empty:
        slowest_index = generation_times.idxmax()
        slowest_attempt = attempts.loc[slowest_index]
        proposed_share = (
            100.0 * float(proposed_generation.max()) / float(proposed_generation.sum())
            if not proposed_generation.empty and proposed_generation.sum() > 0
            else float("nan")
        )
        generation_outlier_note = (
            f"The longest recorded generation attempt was "
            f"{float(generation_times.loc[slowest_index]):.3f} s "
            f"({slowest_attempt['method']}, seed {int(slowest_attempt['master_seed'])}, "
            f"iteration {int(slowest_attempt['iteration'])}). "
        )
        if slowest_attempt["method"] == "proposed":
            generation_outlier_note += (
                f"It accounts for {proposed_share:.1f}% of the proposed method's "
                "recorded generation time, so its mean and interval are sensitive to "
                "this individual observation."
            )

    comparisons_display = comparisons[[
        "baseline_method", "metric", "n_paired_seeds",
        "mean_difference_proposed_minus_baseline", "paired_difference_ci_95_low",
        "paired_difference_ci_95_high", "paired_rank_biserial_effect", "p_value",
        "p_value_holm_within_metric", "status",
    ]].copy()
    comparisons_display["metric"] = comparisons_display["metric"].map(
        lambda value: dict(report_metrics).get(value, value)
    )
    figure_files = sorted(
        path.name for path in (output / "figures").iterdir()
        if path.suffix.lower() in {".png", ".pdf"}
    )
    report = [
        "# Final Experiment Results Report",
        "",
        "## Executive summary",
        "",
        f"The frozen evaluation includes {len(master_seeds)} independent master seeds "
        f"({', '.join(str(seed) for seed in sorted(master_seeds))}), six methods, and "
        f"{actual_valid_completed} valid completed CARLA simulations out of a target of "
        f"{expected_valid_completed}. The per-cell target was {target} "
        f"valid completed runs per method/seed, with a maximum of {max_attempts} attempts "
        "per method/seed; actual shortfalls are reported below.",
        f"The highest descriptive mean critical-scenario discovery rate was {highest_discovery} "
        f"({markdown_number(highest_rate)}%). This is a scenario-discovery outcome, not evidence "
        "of operational AV safety. Five seeds provide limited inferential power.",
        "",
        "## Data sources and integrity",
        "",
        f"Source experiment folders: {', '.join(experiment_ids)}. The master CSV contains "
        f"{len(frame)} result rows ({actual_valid_completed} valid completed); the combined "
        f"attempt log contains {len(attempts)} attempt records, "
        "including persisted interrupted attempts. The analysis checked frozen YAML equality, "
        "expected seeds and methods, result/attempt key uniqueness, unique scenario IDs, valid "
        "completion counts, and attempt ceilings. Target shortfalls are reported without "
        "imputation. Original `results/raw/final_seed_*` data were "
        "read only; experiment records and frozen settings were not changed.",
        "",
        "The independent unit is master seed. Available scenario observations within a "
        "method/seed were aggregated before inference and were not treated as independent "
        "replicates. Under-target cells may have less precise estimates.",
        "",
        "## Method-level results",
        "",
        "Each metric cell is the mean of the five seed-level values followed by a percentile "
        "bootstrap 95% confidence interval. TTC summaries use only finite measurements; missing "
        "TTC values are not imputed. Finite observation counts are provided in the CSV outputs.",
        "",
        markdown_table(method_table, list(method_table.columns), {column: column for column in method_table.columns}),
        "",
        "## Counts and runtime",
        "",
        markdown_table(
            sample_table, sample_columns,
            {column: column.replace("_", " ") for column in sample_columns},
        ),
        "",
        "Per-seed values are in `processed/seed_level_metrics.csv`; descriptive mean, median, "
        "sample standard deviation, and bootstrap CI are in `processed/seed_descriptive_statistics.csv`.",
        generation_outlier_note,
        "",
        "## Target shortfalls",
        "",
        (
            "All method/seed targets were met."
            if completion_shortfalls.empty
            else markdown_table(
                completion_shortfalls,
                list(completion_shortfalls.columns),
                {column: column.replace("_", " ") for column in completion_shortfalls.columns},
            )
        ),
        "",
        "## Metric definitions and denominators",
        "",
        "| Metric | Definition / formula | Denominator / sample |",
        "|---|---|---|",
        f"| Critical-scenario discovery | Valid CARLA-completed runs with a collision OR finite minimum TTC below the frozen 1.0 s threshold | Valid completed runs ({actual_valid_completed} overall; target {expected_valid_completed}) |",
        "| Collision rate | Collision runs | Valid completed runs |",
        "| Collision callback count | Sum of preserved collision-sensor callback records; completeness is reported separately | Recorded run artifacts with callback-list data |",
        "| Collision-run count | Unique completed result rows with collision=true after run_id deduplication | Completed result runs |",
        "| Collision-episode count | Not calculated; no defensible callback-to-episode grouping rule is defined | Not applicable |",
        "| Safety-violation rate | Collision OR finite minimum TTC below 1.0 s OR minimum distance below 8.0 m | Valid completed runs |",
        "| Near-critical rate | Verifier-labeled near-critical valid runs | Valid completed runs |",
        "| Minimum TTC | Per-run minimum finite projected longitudinal TTC inside the frozen 2.5 m lateral conflict corridor; missing remains missing | Finite TTC observations only; finite counts are reported |",
        "| Minimum inter-vehicle distance | Per-run minimum Euclidean distance between ego and NPC vehicle centers | Valid completed runs |",
        "| Parameter-space diversity | Mean pairwise normalized L1 distance over ego speed, NPC speed, initial distance, cut-in time, and simulation duration, computed within seed/method; the fixed-duration coordinate contributes zero difference but remains in the five-coordinate normalization | Pairwise comparisons among valid completed runs in a seed/method |",
        "| Scenario redundancy | Duplicate-flagged generated result rows | Generated result rows; generation failures without a result are not candidates in this denominator |",
        "| Parameter-space coverage | Per variable numeric parameter: `(observed max - observed min) / (frozen upper - frozen lower) × 100`; aggregate is the unweighted mean of four marginal spans | Valid completed runs within seed/method; not joint-volume or probability-mass coverage |",
        "| Scenario validity | Valid completed CARLA runs / CARLA-completed runs | CARLA-completed result rows |",
        "| Invalid-scenario attempt rate | Unique attempt iterations with an invalid-generation outcome or completed-invalid result | All attempt rows |",
        "| CARLA simulation completion | CARLA-completed result rows / all attempt rows | All attempts, including interrupted/failed attempts |",
        "| Valid completion | Valid completed CARLA runs / all attempt rows | All attempt rows |",
        "| Generation time | Mean recorded candidate generation/validation duration | Attempts with a numeric generation-time value |",
        "| Simulation execution time | Mean recorded CARLA wall-clock duration | CARLA-completed result rows |",
        "| LLM retry rate | Attempts with one or more internal LLM retries | All attempt rows for the method |",
        "| Speed tracking error | Mean absolute difference between requested and measured mean speed | Valid completed runs with measured speed summaries |",
        "| Time per critical discovery | Total measured simulation wall time / critical scenarios | Methods with at least one critical run; otherwise NA |",
        "| Feedback uptake | Successor scenario changed the diagnosis-recommended numeric field in the recommended direction | Feedback-conditioned successor artifacts with complete saved provenance; descriptive process indicator |",
        "| Precision / recall / F1 | Not calculated: there is no independent ground-truth label paired with a model prediction. `risk_level` derives from verifier outcomes and is not an independent truth label. | Not applicable |",
        "",
        "Fixed simulation duration and constant categorical settings have no varying range and "
        "are excluded from the marginal coverage aggregate. They remain in the master CSV; fixed "
        "duration contributes zero to the project's five-coordinate diversity calculation.",
        "",
        "## Marginal parameter-space coverage",
        "",
        markdown_table(
            coverage_table, list(coverage_table.columns),
            {column: column.replace("_", " ") for column in coverage_table.columns},
        ),
        "",
        "Observed marginal min-to-max span does not establish dense sampling between observations "
        "or coverage of joint parameter interactions.",
        "",
        "## Feedback uptake and follow-up outcomes",
        "",
        markdown_table(
            feedback_table, list(feedback_table.columns),
            {column: column.replace("_", " ") for column in feedback_table.columns},
        ),
        "",
        "The frozen protocol does not define a validated causal feedback-effectiveness metric. "
        "Guidance adherence and subsequent critical outcomes are therefore descriptive process "
        "indicators; they do not prove that feedback caused a safety improvement.",
        "",
        "## Statistical comparisons",
        "",
        "The proposed method was compared with each baseline using two-sided exact paired "
        "Wilcoxon signed-rank tests on seed-level metrics; signed-rank permutations are "
        "enumerated exactly with average ranks for ties. Reported values include the proposed-minus-"
        "baseline mean paired difference, percentile bootstrap 95% CI of paired differences, "
        "paired rank-biserial effect size, raw p-value, and Holm-adjusted p-value across five "
        "baseline comparisons within each metric. The frozen plan requires at least three paired "
        "seeds; five seeds remain exploratory and low-powered.",
        "",
        markdown_table(
            comparisons_display, list(comparisons_display.columns),
            {column: column.replace("_", " ") for column in comparisons_display.columns},
        ),
        "",
        "No composite score or superiority claim is made. Critical discovery can be desirable "
        "for a validation generator; collision rate describes scenario severity and is not "
        "stand-alone evidence of generator quality or operational danger. The complete comparison "
        "table is `processed/statistical_comparison.csv`.",
        "",
        "## Figures",
        "",
        "Figures are exported at 300 dpi as PNG and as vector PDF. Seed-level uncertainty plots "
        "resample independent seeds. Run-level TTC and distance plots are descriptive and retain "
        "the clustered-seed caveat. Captions are in `figures/figure_captions.md`.",
        "",
    ]
    report.extend(f"- `figures/{name}`" for name in figure_files)
    report.extend([
        "",
        "## Limitations",
        "",
        "- Five independent seeds are a small sample; non-significance does not establish equivalence.",
        "- LLM sampling determinism is not guaranteed by the frozen configuration.",
        "- Generation-time means are sensitive to the longest recorded attempt noted above.",
        "- Marginal range coverage is not a measure of joint-space density or semantic diversity.",
        "- Precision/recall/F1 require independent ground truth and a prediction task, which are absent.",
        "- Feedback adherence and post-feedback outcomes are observational and cannot establish causality.",
        "- These scenario-discovery measurements do not certify an AV controller's operational safety.",
        "",
        "## Main generated data files",
        "",
        f"- `raw/final_experiment_master.csv` — {len(frame)} result rows, including {actual_valid_completed} valid completed simulations.",
        "- `processed/method_comparison.csv` — pooled method-level metrics and denominators.",
        "- `processed/method_seed_summary.csv` — mean and 95% CI by method across seeds.",
        "- `processed/seed_level_metrics.csv` — individual seed/method metrics.",
        "- `processed/seed_descriptive_statistics.csv` — mean, median, SD, and bootstrap CI.",
        "- `processed/parameter_space_coverage.csv` — per-seed marginal coverage values.",
        "- `processed/feedback_effectiveness.csv` — per-seed feedback process indicators.",
        "- `processed/statistical_comparison.csv` — all paired tests, effect sizes, and adjusted p-values.",
        "",
    ])
    return "\n".join(report)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--experiment-ids", nargs="+", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument(
        "--protocol",
        default="FINAL_EXPERIMENT_CONFIG.json",
        help="Protocol JSON used to validate and archive these runs (defaults to the archival protocol).",
    )
    args = parser.parse_args()

    protocol_path = Path(args.protocol)
    if not protocol_path.exists():
        raise SystemExit(f"Protocol file not found: {protocol_path}")
    protocol = json.loads(protocol_path.read_text(encoding="utf-8"))
    budget = protocol["budget"]
    output = Path(args.output_dir)
    if output.exists():
        raise SystemExit(f"Output directory already exists; choose a new path: {output}")

    frames = []
    attempt_frames = []
    raw_run_files = []
    attempt_event_lines = []
    runtime_by_method = {method: 0.0 for method in METHODS}
    master_seeds = []
    frozen_config = None
    for experiment_id in args.experiment_ids:
        root = Path("results/raw") / experiment_id
        results_path = root / "results.csv"
        attempts_path = root / "attempts.csv"
        config_path = root / "config.yaml"
        metadata_path = root / "metadata.json"
        for path in (results_path, attempts_path, config_path, metadata_path):
            if not path.exists():
                raise SystemExit(f"Required experiment artifact missing: {path}")
        config = load_config(config_path)
        validate_yaml_matches_protocol(config, protocol)
        if frozen_config is None:
            frozen_config = config
        elif config != frozen_config:
            raise SystemExit(f"Frozen config mismatch in experiment {experiment_id}")
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        master_seed = int(metadata.get("master_seed", config["experiment"]["random_seed"]))
        if master_seed in master_seeds:
            raise SystemExit(f"Duplicate master seed: {master_seed}")
        master_seeds.append(master_seed)

        frame = pd.read_csv(results_path)
        attempts = pd.read_csv(attempts_path)
        frame["master_seed"] = master_seed
        frame["experiment_id"] = experiment_id
        attempts["master_seed"] = master_seed
        attempts["experiment_id"] = experiment_id
        frames.append(frame)
        attempt_frames.append(attempts)
        raw_run_files.extend(root.glob("*.json"))
        event_path = root / "attempt_events.jsonl"
        if event_path.exists():
            attempt_event_lines.extend(event_path.read_text(encoding="utf-8").splitlines())

        for runtime_path in root.glob("method_runtime_*.json"):
            runtime = json.loads(runtime_path.read_text(encoding="utf-8"))
            method = runtime["method"]
            runtime_by_method[method] = runtime_by_method.get(method, 0.0) + float(runtime["runtime_s"])

    frame = pd.concat(frames, ignore_index=True)
    frame = recompute_run_metrics_from_artifacts(
        frame,
        Path("results/raw"),
    )
    attempts = pd.concat(attempt_frames, ignore_index=True)
    expected_methods = set(METHODS)
    expected_seeds = set(budget["independent_master_seeds"])
    if set(master_seeds) != expected_seeds:
        raise SystemExit(
            "Final experiment seeds do not match the frozen configuration: "
            f"expected {sorted(expected_seeds)}, found {sorted(master_seeds)}"
        )
    observed_methods = set(frame["method"].dropna()) | set(attempts["method"].dropna())
    if observed_methods != expected_methods:
        raise SystemExit("The combined attempts/results do not contain exactly the six methods")
    if frame.duplicated(["master_seed", "method", "iteration"]).any():
        raise SystemExit("Duplicate result key found for master seed/method/iteration")
    if attempts.duplicated(["master_seed", "method", "iteration"]).any():
        raise SystemExit("Duplicate attempt key found for master seed/method/iteration")
    if frame["scenario_id"].duplicated().any():
        raise SystemExit("Duplicate canonical scenario ID found in combined results")
    target = int(budget["target_valid_completed_simulations_per_method_per_seed"])
    max_attempts = int(budget["maximum_attempts_per_method_per_seed"])
    for seed in sorted(master_seeds):
        for method in METHODS:
            result_group = frame[
                (frame["master_seed"] == seed) & (frame["method"] == method)
            ]
            attempt_group = attempts[
                (attempts["master_seed"] == seed) & (attempts["method"] == method)
            ]
            completed = result_group["simulation_completed"].map(
                lambda value: str(value).strip().lower() in {"true", "1"}
            )
            valid = result_group["valid"].map(
                lambda value: str(value).strip().lower() in {"true", "1"}
            )
            valid_count = int((completed & valid).sum())
            if valid_count > target:
                raise SystemExit(
                    f"{seed}/{method} has {valid_count} valid completed results, "
                    f"exceeding the frozen target of {target}"
                )
            if attempt_group["iteration"].nunique() > max_attempts:
                raise SystemExit(
                    f"{seed}/{method} exceeds the frozen {max_attempts}-attempt ceiling"
                )

    completion_shortfalls = completion_shortfall_table(
        frame,
        attempts,
        master_seeds,
        target,
        max_attempts,
    )
    output.mkdir(parents=True)
    raw_dir = output / "raw"
    processed_dir = output / "processed"
    figure_dir = output / "figures"
    raw_dir.mkdir()
    processed_dir.mkdir()
    figure_dir.mkdir()
    scenario_dir = raw_dir / "scenario_and_simulation_json"
    scenario_dir.mkdir()
    for source_path in raw_run_files:
        shutil.copy2(source_path, scenario_dir / source_path.name)
    frame.to_csv(raw_dir / "final_experiment_master.csv", index=False)
    attempts.to_csv(raw_dir / "attempts.csv", index=False)
    (raw_dir / "attempt_events.jsonl").write_text(
        "\n".join(attempt_event_lines) + ("\n" if attempt_event_lines else ""),
        encoding="utf-8",
    )

    summary = summarize(frame, frozen_config, attempts, runtime_by_method)
    seed_metrics = seed_level_metrics(frame, frozen_config, attempts)
    seed_summary = summarize_seed_metrics(seed_metrics)
    comparisons = compare_seed_metrics(seed_metrics)
    parameter_coverage = build_parameter_coverage(frame, frozen_config)
    feedback_summary = build_feedback_metrics(frame, frozen_config)
    summary.to_csv(processed_dir / "method_comparison.csv", index=False)
    summary.to_csv(processed_dir / "summary_metrics.csv", index=False)
    seed_metrics.to_csv(processed_dir / "seed_level_metrics.csv", index=False)
    seed_summary.to_csv(processed_dir / "seed_descriptive_statistics.csv", index=False)
    comparisons.to_csv(processed_dir / "statistical_comparison.csv", index=False)
    completion_shortfalls.to_csv(
        processed_dir / "target_shortfalls.csv",
        index=False,
    )
    parameter_coverage.to_csv(processed_dir / "parameter_space_coverage.csv", index=False)
    feedback_summary.to_csv(processed_dir / "feedback_effectiveness.csv", index=False)
    make_publication_plots(seed_metrics, figure_dir, feedback_summary)
    make_scenario_distribution_plots(frame, figure_dir)
    shutil.copy2(protocol_path, output / "FINAL_EXPERIMENT_CONFIG.json")

    figure_captions = [
        "Seed-level critical-scenario discovery rates with percentile-bootstrap 95% CIs.",
        "Seed-level collision rates; collision frequency describes scenario severity.",
        "Mean finite minimum projected TTC aggregated within seed; missing TTC is not imputed.",
        "Mean per-run minimum ego-NPC center distance, aggregated within seed.",
        "Duplicate rate against each method's recent scenario history.",
        "Mean pairwise normalized L1 distance over effective numeric parameters, within seed.",
        "Mean observed marginal min-to-max range as a percentage of the frozen range; not volume coverage.",
        "Valid completed scenarios divided by CARLA-completed simulations.",
        "CARLA-completed scenarios divided by all attempt rows.",
        "Valid completed simulations divided by all attempt rows.",
        "Mean scenario generation/validation time per attempt.",
        "Mean CARLA wall-clock duration per completed simulation.",
        "Critical scenario discovery rate for each independent master seed.",
        "Separate selected metrics; no composite method score is computed.",
        "Guidance adherence among feedback-conditioned proposed iterations; descriptive process metric.",
        "Per-run minimum finite TTC distributions; scenarios are clustered within seed.",
        "Per-run minimum-distance distributions; scenarios are clustered within seed.",
        "Seed-level safety violation rates under the frozen collision/TTC/distance rule.",
        "Verifier-defined near-critical scenario rates by method.",
        "Attempts with one or more internal LLM retries, divided by method attempts.",
    ]
    figure_names = [
        "critical_scenario_rate_pct", "collision_rate_pct", "mean_min_ttc_s",
        "mean_min_distance_m", "redundancy_rate_pct", "parameter_space_diversity",
        "parameter_space_coverage_pct", "scenario_validity_rate_pct",
        "carla_simulation_completion_rate_pct", "simulation_completion_rate_pct",
        "average_generation_time_s", "average_simulation_runtime_s",
        "critical_discovery_across_seeds", "overall_method_comparison",
        "feedback_guidance_adherence", "scenario_minimum_ttc", "scenario_minimum_distance",
        "safety_violation_rate_pct", "near_critical_rate_pct", "llm_retry_rate_pct",
    ]
    (figure_dir / "figure_captions.md").write_text(
        "# Figure captions\n\n" + "\n".join(
            f"{index}. `{name}`: {caption}" for index, (name, caption) in enumerate(zip(figure_names, figure_captions), 1)
        ) + "\n",
        encoding="utf-8",
    )

    primary = summary.set_index("method").reindex(METHODS).reset_index()
    table_one_columns = [
        "method", "critical_scenario_rate_pct", "collision_rate_pct", "mean_min_ttc_s",
        "mean_min_cut_in_ttc_s",
        "mean_min_distance_m", "redundancy_rate_pct", "mean_pairwise_effective_parameter_distance",
        "scenario_validity_rate_pct", "completion_rate_pct", "total_experiment_runtime_s",
    ]
    table_one_labels = {
        "method": "Method", "critical_scenario_rate_pct": "Critical discovery (%)",
        "collision_rate_pct": "Collision (%)", "mean_min_ttc_s": "Mean min TTC (s)",
        "mean_min_cut_in_ttc_s": "Mean cut-in predicted TTC (s)",
        "mean_min_distance_m": "Mean min distance (m)", "redundancy_rate_pct": "Redundancy (%)",
        "mean_pairwise_effective_parameter_distance": "Diversity (normalized L1)",
        "scenario_validity_rate_pct": "Validity (%)", "completion_rate_pct": "Valid completion (%)",
        "total_experiment_runtime_s": "Runtime (s)",
    }
    table_two_labels = {
        "method": "Method", "attempts": "Attempts", "completed_simulations": "Completed CARLA",
        "failed_simulations": "Failed attempts", "invalid_scenarios": "Invalid scenarios",
        "unique_scenario_count": "Unique parameter vectors", "total_experiment_runtime_s": "Runtime (s)",
    }
    table_two_columns = ["method"] + ATTEMPT_METRICS
    attempt_table = primary[table_two_columns]
    comparison_subset = comparisons[
        comparisons.metric.isin([
            "critical_scenario_rate_pct", "collision_rate_pct", "mean_min_ttc_s",
            "mean_min_cut_in_ttc_s",
            "mean_min_distance_m", "parameter_space_diversity", "scenario_validity_rate_pct",
        ])
    ]
    table_three_columns = [
        "baseline_method", "metric", "n_paired_seeds",
        "mean_difference_proposed_minus_baseline", "paired_difference_ci_95_low",
        "paired_difference_ci_95_high", "paired_rank_biserial_effect",
        "p_value", "p_value_holm_within_metric", "status",
    ]
    table_three_labels = {
        "baseline_method": "Baseline", "metric": "Metric", "n_paired_seeds": "Paired seeds",
        "mean_difference_proposed_minus_baseline": "Proposed - baseline",
        "paired_difference_ci_95_low": "95% CI low", "paired_difference_ci_95_high": "95% CI high",
        "paired_rank_biserial_effect": "Rank-biserial effect", "p_value": "p",
        "p_value_holm_within_metric": "Holm-adjusted p", "status": "Inference status",
    }
    report = [
        "# Statistical Analysis Report",
        "",
        f"Independent master seeds: {', '.join(str(seed) for seed in sorted(master_seeds))}.",
        f"Seed-level independent units: {len(master_seeds)}. Scenario observations within one seed are aggregated before inference.",
        "",
        "## Tests and uncertainty",
        "Per-method descriptive summaries use seed-level means/rates, medians, sample standard deviations, and percentile bootstrap 95% confidence intervals. Proposed-versus-baseline comparisons use two-sided paired Wilcoxon signed-rank tests on seed-level metrics. Paired rank-biserial effect sizes are reported. Holm correction is applied across the "
        f"{len(METHODS) - 1} baselines separately within each metric. Fewer than three paired seeds is marked insufficient; five seeds remain exploratory and low-powered.",
        "",
        "A higher critical-scenario discovery rate is desirable for a validation generator. Collision rate is reported as severity and is not interpreted alone as better or worse. Missing TTC values remain missing. No composite score is calculated.",
        "",
        "## Method comparison",
        markdown_table(primary, table_one_columns, table_one_labels),
        "",
        "## Attempt and completion accounting",
        markdown_table(attempt_table, table_two_columns, table_two_labels),
        "",
        "## Proposed method versus baselines",
        markdown_table(comparison_subset, table_three_columns, table_three_labels),
        "",
        "Target shortfalls are listed in `processed/target_shortfalls.csv`; the detailed "
        "per-metric comparison table is `processed/statistical_comparison.csv`. All scenario "
        "and attempt records remain in `raw/` and their original experiment folders.",
        "",
    ]
    (output / "STATISTICAL_ANALYSIS_REPORT.md").write_text("\n".join(report), encoding="utf-8")
    final_report = build_final_report(
        output,
        frame,
        attempts,
        summary,
        seed_metrics,
        seed_summary,
        comparisons,
        parameter_coverage,
        feedback_summary,
        args.experiment_ids,
        master_seeds,
        target,
        max_attempts,
        completion_shortfalls,
    )
    (output / "FINAL_EXPERIMENT_REPORT.md").write_text(final_report, encoding="utf-8")
    (output / "STATISTICAL_ANALYSIS_REPORT.md").write_text(final_report, encoding="utf-8")
    (output / "experiment_log.md").write_text(
        "# Final evaluation experiment log\n\n" +
        "Source experiment IDs: " + ", ".join(args.experiment_ids) + "\n\n" +
        f"Master seeds: {', '.join(str(seed) for seed in sorted(master_seeds))}\n\n" +
        f"Raw scenario rows: {len(frame)}; attempt rows: {len(attempts)}.\n",
        encoding="utf-8",
    )
    print("Final comparison artifacts:", output)
    print("Master seeds:", sorted(master_seeds))
    print("Raw scenario rows:", len(frame), "attempt rows:", len(attempts))
    print(summary.to_string(index=False))


if __name__ == "__main__":
    main()
