# Statistical Analysis Report

Independent master seeds: 9003.
Seed-level independent units: 1. Scenario observations within one seed are aggregated before inference.

## Tests and uncertainty
Per-method descriptive summaries use seed-level means/rates, medians, sample standard deviations, and percentile bootstrap 95% confidence intervals. Proposed-versus-baseline comparisons use two-sided paired Wilcoxon signed-rank tests on seed-level metrics. Paired rank-biserial effect sizes are reported. Holm correction is applied across the four baselines separately within each metric. Fewer than three paired seeds is marked insufficient; five seeds remain exploratory and low-powered.

A higher critical-scenario discovery rate is desirable for a validation generator. Collision rate is reported as severity and is not interpreted alone as better or worse. Missing TTC values remain missing. No composite score is calculated.

## Method comparison
| Method | Critical discovery (%) | Collision (%) | Mean min TTC (s) | Mean min distance (m) | Redundancy (%) | Diversity (normalized L1) | Validity (%) | Valid completion (%) | Runtime (s) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| random | 0.000 | 0.000 | NA | 4.009 | 0.000 | 0.306 | 100.000 | 100.000 | 6.101 |
| search_only | 0.000 | 0.000 | NA | 4.005 | 0.000 | 0.006 | 100.000 | 100.000 | 5.921 |
| llm_only | 0.000 | 0.000 | NA | 4.008 | 0.000 | 0.098 | 100.000 | 100.000 | 24.863 |
| proposed | 0.000 | 0.000 | NA | 4.010 | 0.000 | 0.112 | 100.000 | 100.000 | 33.114 |
| fgbm | 0.000 | 0.000 | NA | 4.002 | 0.000 | 0.006 | 100.000 | 100.000 | 30.995 |

## Attempt and completion accounting
| Method | Attempts | Completed CARLA | Failed attempts | Invalid scenarios | Unique parameter vectors | Runtime (s) |
| --- | --- | --- | --- | --- | --- | --- |
| random | 2 | 2 | 0 | 0 | 2 | 6.101 |
| search_only | 2 | 2 | 0 | 0 | 2 | 5.921 |
| llm_only | 2 | 2 | 0 | 0 | 2 | 24.863 |
| proposed | 2 | 2 | 0 | 0 | 2 | 33.114 |
| fgbm | 2 | 2 | 0 | 0 | 2 | 30.995 |

## Proposed method versus baselines
| Baseline | Metric | Paired seeds | Proposed - baseline | 95% CI low | 95% CI high | Rank-biserial effect | p | Holm-adjusted p | Inference status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| fgbm | critical_scenario_rate_pct | 1 | 0.000 | NA | NA | NA | NA | NA | insufficient_independent_seeds |
| llm_only | critical_scenario_rate_pct | 1 | 0.000 | NA | NA | NA | NA | NA | insufficient_independent_seeds |
| random | critical_scenario_rate_pct | 1 | 0.000 | NA | NA | NA | NA | NA | insufficient_independent_seeds |
| search_only | critical_scenario_rate_pct | 1 | 0.000 | NA | NA | NA | NA | NA | insufficient_independent_seeds |
| fgbm | collision_rate_pct | 1 | 0.000 | NA | NA | NA | NA | NA | insufficient_independent_seeds |
| llm_only | collision_rate_pct | 1 | 0.000 | NA | NA | NA | NA | NA | insufficient_independent_seeds |
| random | collision_rate_pct | 1 | 0.000 | NA | NA | NA | NA | NA | insufficient_independent_seeds |
| search_only | collision_rate_pct | 1 | 0.000 | NA | NA | NA | NA | NA | insufficient_independent_seeds |
| fgbm | mean_min_ttc_s | 0 | NA | NA | NA | NA | NA | NA | insufficient_independent_seeds |
| llm_only | mean_min_ttc_s | 0 | NA | NA | NA | NA | NA | NA | insufficient_independent_seeds |
| random | mean_min_ttc_s | 0 | NA | NA | NA | NA | NA | NA | insufficient_independent_seeds |
| search_only | mean_min_ttc_s | 0 | NA | NA | NA | NA | NA | NA | insufficient_independent_seeds |
| fgbm | mean_min_distance_m | 1 | 0.009 | NA | NA | NA | NA | NA | insufficient_independent_seeds |
| llm_only | mean_min_distance_m | 1 | 0.002 | NA | NA | NA | NA | NA | insufficient_independent_seeds |
| random | mean_min_distance_m | 1 | 0.002 | NA | NA | NA | NA | NA | insufficient_independent_seeds |
| search_only | mean_min_distance_m | 1 | 0.006 | NA | NA | NA | NA | NA | insufficient_independent_seeds |
| fgbm | parameter_space_diversity | 1 | 0.106 | NA | NA | NA | NA | NA | insufficient_independent_seeds |
| llm_only | parameter_space_diversity | 1 | 0.014 | NA | NA | NA | NA | NA | insufficient_independent_seeds |
| random | parameter_space_diversity | 1 | -0.194 | NA | NA | NA | NA | NA | insufficient_independent_seeds |
| search_only | parameter_space_diversity | 1 | 0.106 | NA | NA | NA | NA | NA | insufficient_independent_seeds |
| fgbm | scenario_validity_rate_pct | 1 | 0.000 | NA | NA | NA | NA | NA | insufficient_independent_seeds |
| llm_only | scenario_validity_rate_pct | 1 | 0.000 | NA | NA | NA | NA | NA | insufficient_independent_seeds |
| random | scenario_validity_rate_pct | 1 | 0.000 | NA | NA | NA | NA | NA | insufficient_independent_seeds |
| search_only | scenario_validity_rate_pct | 1 | 0.000 | NA | NA | NA | NA | NA | insufficient_independent_seeds |

The detailed per-metric comparison table is `processed/statistical_comparison.csv`; all scenario and attempt records remain in `raw/` and their original experiment folders.
