# Statistical Analysis Report

Independent master seeds: 4101.
Seed-level independent units: 1. Scenario observations within one seed are aggregated before inference.

## Tests and uncertainty
Per-method descriptive summaries use seed-level means/rates, medians, sample standard deviations, and percentile bootstrap 95% confidence intervals. Proposed-versus-baseline comparisons use two-sided paired Wilcoxon signed-rank tests on seed-level metrics. Paired rank-biserial effect sizes are reported. Holm correction is applied across the four baselines separately within each metric. Fewer than three paired seeds is marked insufficient; five seeds remain exploratory and low-powered.

A higher critical-scenario discovery rate is desirable for a validation generator. Collision rate is reported as severity and is not interpreted alone as better or worse. Missing TTC values remain missing. No composite score is calculated.

## Method comparison
| Method | Critical discovery (%) | Collision (%) | Mean min TTC (s) | Mean min distance (m) | Redundancy (%) | Diversity (normalized L1) | Validity (%) | Valid completion (%) | Runtime (s) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| random | 0.000 | 0.000 | NA | 4.004 | 0.000 | 0.240 | 100.000 | 100.000 | 29.124 |
| search_only | 0.000 | 0.000 | NA | 4.009 | 0.000 | 0.022 | 100.000 | 100.000 | 29.346 |
| llm_only | 0.000 | 0.000 | NA | 4.004 | 20.000 | 0.054 | 100.000 | 100.000 | 158.277 |
| proposed | 10.000 | 10.000 | 1.134 | 4.009 | 0.000 | 0.203 | 100.000 | 90.909 | 227.030 |
| fgbm | 0.000 | 0.000 | NA | 4.012 | 0.000 | 0.146 | 100.000 | 100.000 | 237.151 |

## Attempt and completion accounting
| Method | Attempts | Completed CARLA | Failed attempts | Invalid scenarios | Unique parameter vectors | Runtime (s) |
| --- | --- | --- | --- | --- | --- | --- |
| random | 10 | 10 | 0 | 0 | 10 | 29.124 |
| search_only | 10 | 10 | 0 | 0 | 10 | 29.346 |
| llm_only | 10 | 10 | 0 | 0 | 8 | 158.277 |
| proposed | 11 | 10 | 1 | 0 | 10 | 227.030 |
| fgbm | 10 | 10 | 0 | 0 | 10 | 237.151 |

## Proposed method versus baselines
| Baseline | Metric | Paired seeds | Proposed - baseline | 95% CI low | 95% CI high | Rank-biserial effect | p | Holm-adjusted p | Inference status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| fgbm | critical_scenario_rate_pct | 1 | 10.000 | NA | NA | NA | NA | NA | insufficient_independent_seeds |
| llm_only | critical_scenario_rate_pct | 1 | 10.000 | NA | NA | NA | NA | NA | insufficient_independent_seeds |
| random | critical_scenario_rate_pct | 1 | 10.000 | NA | NA | NA | NA | NA | insufficient_independent_seeds |
| search_only | critical_scenario_rate_pct | 1 | 10.000 | NA | NA | NA | NA | NA | insufficient_independent_seeds |
| fgbm | collision_rate_pct | 1 | 10.000 | NA | NA | NA | NA | NA | insufficient_independent_seeds |
| llm_only | collision_rate_pct | 1 | 10.000 | NA | NA | NA | NA | NA | insufficient_independent_seeds |
| random | collision_rate_pct | 1 | 10.000 | NA | NA | NA | NA | NA | insufficient_independent_seeds |
| search_only | collision_rate_pct | 1 | 10.000 | NA | NA | NA | NA | NA | insufficient_independent_seeds |
| fgbm | mean_min_ttc_s | 0 | NA | NA | NA | NA | NA | NA | insufficient_independent_seeds |
| llm_only | mean_min_ttc_s | 0 | NA | NA | NA | NA | NA | NA | insufficient_independent_seeds |
| random | mean_min_ttc_s | 0 | NA | NA | NA | NA | NA | NA | insufficient_independent_seeds |
| search_only | mean_min_ttc_s | 0 | NA | NA | NA | NA | NA | NA | insufficient_independent_seeds |
| fgbm | mean_min_distance_m | 1 | -0.004 | NA | NA | NA | NA | NA | insufficient_independent_seeds |
| llm_only | mean_min_distance_m | 1 | 0.005 | NA | NA | NA | NA | NA | insufficient_independent_seeds |
| random | mean_min_distance_m | 1 | 0.004 | NA | NA | NA | NA | NA | insufficient_independent_seeds |
| search_only | mean_min_distance_m | 1 | -0.000 | NA | NA | NA | NA | NA | insufficient_independent_seeds |
| fgbm | parameter_space_diversity | 1 | 0.057 | NA | NA | NA | NA | NA | insufficient_independent_seeds |
| llm_only | parameter_space_diversity | 1 | 0.149 | NA | NA | NA | NA | NA | insufficient_independent_seeds |
| random | parameter_space_diversity | 1 | -0.036 | NA | NA | NA | NA | NA | insufficient_independent_seeds |
| search_only | parameter_space_diversity | 1 | 0.181 | NA | NA | NA | NA | NA | insufficient_independent_seeds |
| fgbm | scenario_validity_rate_pct | 1 | 0.000 | NA | NA | NA | NA | NA | insufficient_independent_seeds |
| llm_only | scenario_validity_rate_pct | 1 | 0.000 | NA | NA | NA | NA | NA | insufficient_independent_seeds |
| random | scenario_validity_rate_pct | 1 | 0.000 | NA | NA | NA | NA | NA | insufficient_independent_seeds |
| search_only | scenario_validity_rate_pct | 1 | 0.000 | NA | NA | NA | NA | NA | insufficient_independent_seeds |

The detailed per-metric comparison table is `processed/statistical_comparison.csv`; all scenario and attempt records remain in `raw/` and their original experiment folders.
