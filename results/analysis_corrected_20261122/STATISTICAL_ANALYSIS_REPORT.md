# Final Experiment Results Report

## Executive summary

The frozen evaluation includes 5 independent master seeds (4101, 4102, 4103, 4104, 4105), five methods, and 250 valid completed CARLA simulation records. The target was 10 valid completed runs per method/seed, with a maximum of 12 attempts per method/seed; the analysis pipeline verified these counts before proceeding.
The highest descriptive mean critical-scenario discovery rate was random (6.000%). This is a scenario-discovery outcome, not evidence of operational AV safety. Five seeds provide limited inferential power.

## Data sources and integrity

Source experiment folders: final_seed_4101, final_seed_4102, final_seed_4103, final_seed_4104, final_seed_4105. The master CSV contains 250 rows; the combined attempt log contains 253 attempt records, including persisted interrupted attempts. The analysis checked frozen YAML equality, expected seeds and methods, result/attempt key uniqueness, unique scenario IDs, target valid completions, and attempt ceilings. Original `results/raw/final_seed_*` data were read only; experiment records and frozen settings were not changed.

The independent unit is master seed. The 10 scenario observations within a method/seed were aggregated before inference and were not treated as independent replicates.

## Method-level results

Each metric cell is the mean of the five seed-level values followed by a percentile bootstrap 95% confidence interval. TTC summaries use only finite measurements; missing TTC values are not imputed. Finite observation counts are provided in the CSV outputs.

| method | Critical discovery (%) | Collision (%) | Safety violation (%) | Near-critical (%) | Mean finite min TTC (s) | Mean cut-in predicted TTC (s) | Mean min distance (m) | Redundancy (%) | Invalid attempts (%) | Diversity (normalized L1) | Marginal range coverage (%) | Validity among CARLA-completed (%) | CARLA completion (%) | Valid completion (%) | Generation time (s/attempt) | CARLA time (s/run) | LLM retry rate (%) | Fallback use (%) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| random | 6.000 [2.000, 10.000] | 6.000 [2.000, 10.000] | 100.000 [100.000, 100.000] | 0.000 [0.000, 0.000] | 31.134 [14.185, 42.466] | NA [NA, NA] | 4.007 [4.003, 4.011] | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.318 [0.301, 0.334] | 79.088 [76.352, 81.824] | 100.000 [100.000, 100.000] | 100.000 [100.000, 100.000] | 100.000 [100.000, 100.000] | 0.002 [0.002, 0.003] | 3.884 [2.769, 5.071] | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] |
| search_only | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 100.000 [100.000, 100.000] | 0.000 [0.000, 0.000] | NA [NA, NA] | NA [NA, NA] | 3.950 [3.826, 4.013] | 6.000 [0.000, 18.000] | 0.000 [0.000, 0.000] | 0.029 [0.028, 0.033] | 7.109 [6.750, 7.827] | 100.000 [100.000, 100.000] | 100.000 [100.000, 100.000] | 100.000 [100.000, 100.000] | 0.002 [0.002, 0.003] | 4.295 [3.283, 5.307] | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] |
| llm_only | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 100.000 [100.000, 100.000] | 0.000 [0.000, 0.000] | NA [NA, NA] | NA [NA, NA] | 4.005 [4.004, 4.006] | 28.000 [20.000, 36.000] | 0.000 [0.000, 0.000] | 0.088 [0.070, 0.105] | 23.710 [18.710, 28.710] | 100.000 [100.000, 100.000] | 98.182 [94.545, 100.000] | 98.182 [94.545, 100.000] | 11.382 [10.536, 12.228] | 5.265 [3.416, 7.384] | 8.000 [2.000, 14.000] | 0.000 [0.000, 0.000] |
| proposed | 4.000 [0.000, 8.000] | 4.000 [0.000, 8.000] | 100.000 [100.000, 100.000] | 0.000 [0.000, 0.000] | 3.943 [NA, NA] | NA [NA, NA] | 4.005 [3.996, 4.011] | 2.000 [0.000, 6.000] | 0.000 [0.000, 0.000] | 0.242 [0.219, 0.264] | 66.689 [60.607, 72.409] | 100.000 [100.000, 100.000] | 98.182 [94.545, 100.000] | 98.182 [94.545, 100.000] | 168.939 [21.266, 463.531] | 5.733 [2.815, 10.879] | 4.000 [0.000, 8.000] | 0.000 [0.000, 0.000] |
| fgbm | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 100.000 [100.000, 100.000] | 0.000 [0.000, 0.000] | NA [NA, NA] | NA [NA, NA] | 4.011 [4.010, 4.012] | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.148 [0.118, 0.175] | 35.924 [28.971, 42.712] | 100.000 [100.000, 100.000] | 98.182 [94.545, 100.000] | 98.182 [94.545, 100.000] | 23.139 [20.606, 27.287] | 3.408 [2.854, 4.343] | 0.000 [0.000, 0.000] | 64.727 [56.727, 70.000] |

## Counts and runtime

| method | attempts | completed simulations | valid completed simulations | collision run count | collision callback count | collision callback count observed | collision callback count known runs | collision callback count complete | collision episode count | collision episode count status | failed simulations | invalid scenarios | invalid scenario rate pct | finite min ttc count | safety violation count | safety violation rate pct | finite min cut in ttc count | near critical rate pct | unique scenario count | llm retry count | llm retry rate pct | fallback use rate pct | mean abs ego speed tracking error kmh | mean abs npc speed tracking error kmh | simulation time per critical scenario s | total experiment runtime s |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| random | 50 | 50 | 50 | 3 | NA | 0 | 0 | False | NA | not_calculated_no_episode_grouping_rule | 0 | 0 | 0.000 | 4 | 50 | 100.000 | 0 | 0.000 | 50 | 0 | 0.000 | 0.000 | 4.811 | 12.155 | 64.725 | 206.904 |
| search_only | 50 | 50 | 50 | 0 | NA | 0 | 0 | False | NA | not_calculated_no_episode_grouping_rule | 0 | 0 | 0.000 | 0 | 50 | 100.000 | 0 | 0.000 | 48 | 0 | 0.000 | 0.000 | 5.295 | 21.990 | NA | 228.815 |
| llm_only | 51 | 50 | 50 | 0 | NA | 0 | 0 | False | NA | not_calculated_no_episode_grouping_rule | 1 | 0 | 0.000 | 0 | 50 | 100.000 | 0 | 0.000 | 21 | 4 | 7.843 | 0.000 | 4.944 | 10.558 | NA | 751.836 |
| proposed | 51 | 50 | 50 | 2 | NA | 0 | 0 | False | NA | not_calculated_no_episode_grouping_rule | 1 | 0 | 0.000 | 1 | 50 | 100.000 | 0 | 0.000 | 48 | 2 | 3.922 | 0.000 | 5.676 | 10.528 | 143.324 | 8734.698 |
| fgbm | 51 | 50 | 50 | 0 | NA | 0 | 0 | False | NA | not_calculated_no_episode_grouping_rule | 1 | 0 | 0.000 | 0 | 50 | 100.000 | 0 | 0.000 | 48 | 0 | 0.000 | 64.706 | 4.883 | 8.280 | NA | 1254.311 |

Per-seed values are in `processed/seed_level_metrics.csv`; descriptive mean, median, sample standard deviation, and bootstrap CI are in `processed/seed_descriptive_statistics.csv`.
The longest recorded generation attempt was 7277.305 s (proposed, seed 4104, iteration 5). It accounts for 86.2% of the proposed method's recorded generation time, so its mean and interval are sensitive to this individual observation.

## Metric definitions and denominators

| Metric | Definition / formula | Denominator / sample |
|---|---|---|
| Critical-scenario discovery | Valid CARLA-completed runs with a collision OR finite minimum TTC below the frozen 1.0 s threshold | Valid completed runs (250 overall) |
| Collision rate | Collision runs | Valid completed runs |
| Collision callback count | Sum of preserved collision-sensor callback records; completeness is reported separately | Recorded run artifacts with callback-list data |
| Collision-run count | Unique completed result rows with collision=true after run_id deduplication | Completed result runs |
| Collision-episode count | Not calculated; no defensible callback-to-episode grouping rule is defined | Not applicable |
| Safety-violation rate | Collision OR finite minimum TTC below 1.0 s OR minimum distance below 8.0 m | Valid completed runs |
| Near-critical rate | Verifier-labeled near-critical valid runs | Valid completed runs |
| Minimum TTC | Per-run minimum finite projected longitudinal TTC inside the frozen 2.5 m lateral conflict corridor; missing remains missing | Finite TTC observations only; finite counts are reported |
| Minimum inter-vehicle distance | Per-run minimum Euclidean distance between ego and NPC vehicle centers | Valid completed runs |
| Parameter-space diversity | Mean pairwise normalized L1 distance over ego speed, NPC speed, initial distance, cut-in time, and simulation duration, computed within seed/method; the fixed-duration coordinate contributes zero difference but remains in the five-coordinate normalization | Pairwise comparisons among valid completed runs in a seed/method |
| Scenario redundancy | Duplicate-flagged generated result rows | Generated result rows; generation failures without a result are not candidates in this denominator |
| Parameter-space coverage | Per variable numeric parameter: `(observed max - observed min) / (frozen upper - frozen lower) × 100`; aggregate is the unweighted mean of four marginal spans | Valid completed runs within seed/method; not joint-volume or probability-mass coverage |
| Scenario validity | Valid completed CARLA runs / CARLA-completed runs | CARLA-completed result rows |
| Invalid-scenario attempt rate | Unique attempt iterations with an invalid-generation outcome or completed-invalid result | All attempt rows |
| CARLA simulation completion | CARLA-completed result rows / all attempt rows | All attempts, including interrupted/failed attempts |
| Valid completion | Valid completed CARLA runs / all attempt rows | All attempt rows |
| Generation time | Mean recorded candidate generation/validation duration | Attempts with a numeric generation-time value |
| Simulation execution time | Mean recorded CARLA wall-clock duration | CARLA-completed result rows |
| LLM retry rate | Attempts with one or more internal LLM retries | All attempt rows for the method |
| FGBM fallback rate | Attempts using deterministic fallback | All FGBM attempts |
| Speed tracking error | Mean absolute difference between requested and measured mean speed | Valid completed runs with measured speed summaries |
| Time per critical discovery | Total measured simulation wall time / critical scenarios | Methods with at least one critical run; otherwise NA |
| Feedback uptake | Successor scenario changed the diagnosis-recommended numeric field in the recommended direction | Feedback-conditioned successor artifacts with complete saved provenance; descriptive process indicator |
| Precision / recall / F1 | Not calculated: there is no independent ground-truth label paired with a model prediction. `risk_level` derives from verifier outcomes and is not an independent truth label. | Not applicable |

Fixed simulation duration and constant categorical settings have no varying range and are excluded from the marginal coverage aggregate. They remain in the master CSV; fixed duration contributes zero to the project's five-coordinate diversity calculation.

## Marginal parameter-space coverage

| method | ego speed kmh range coverage pct | npc speed kmh range coverage pct | initial distance m range coverage pct | cut in time s range coverage pct |
| --- | --- | --- | --- | --- |
| fgbm | 27.750 | 28.889 | 52.057 | 35.000 |
| llm_only | 25.000 | 22.222 | 34.286 | 13.333 |
| proposed | 57.000 | 74.222 | 67.200 | 68.333 |
| random | 77.121 | 81.629 | 82.372 | 75.230 |
| search_only | 0.000 | 4.000 | 24.436 | 0.000 |

Observed marginal min-to-max span does not establish dense sampling between observations or coverage of joint parameter interactions.

## Feedback uptake and follow-up outcomes

| method | feedback steps | adherent steps | guidance adherence pct | valid feedback followups | critical feedback followups | critical rate after feedback pct | fallback steps | fallback rate among feedback steps pct |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| fgbm | 45 | 44 | 97.778 | 45 | 0 | 0.000 | 33 | 73.333 |
| llm_only | 0 | 0 | NA | 0 | 0 | NA | 0 | NA |
| proposed | 45 | 24 | 53.333 | 45 | 2 | 4.444 | 0 | 0.000 |
| random | 0 | 0 | NA | 0 | 0 | NA | 0 | NA |
| search_only | 0 | 0 | NA | 0 | 0 | NA | 0 | NA |

The frozen protocol does not define a validated causal feedback-effectiveness metric. Guidance adherence and subsequent critical outcomes are therefore descriptive process indicators; they do not prove that feedback caused a safety improvement. FGBM fallback use is reported separately.

## Statistical comparisons

The proposed method was compared with each baseline using two-sided exact paired Wilcoxon signed-rank tests on seed-level metrics; signed-rank permutations are enumerated exactly with average ranks for ties. Reported values include the proposed-minus-baseline mean paired difference, percentile bootstrap 95% CI of paired differences, paired rank-biserial effect size, raw p-value, and Holm-adjusted p-value across four baseline comparisons within each metric. The frozen plan requires at least three paired seeds; five seeds remain exploratory and low-powered.

| baseline method | metric | n paired seeds | mean difference proposed minus baseline | paired difference ci 95 low | paired difference ci 95 high | paired rank biserial effect | p value | p value holm within metric | status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| fgbm | Critical discovery (%) | 5 | 4.000 | 0.000 | 8.000 | 1.000 | 0.500 | 1.000 | paired_seed_level_exploratory |
| llm_only | Critical discovery (%) | 5 | 4.000 | 0.000 | 8.000 | 1.000 | 0.500 | 1.000 | paired_seed_level_exploratory |
| random | Critical discovery (%) | 5 | -2.000 | -8.000 | 4.000 | -0.333 | 1.000 | 1.000 | paired_seed_level_exploratory |
| search_only | Critical discovery (%) | 5 | 4.000 | 0.000 | 8.000 | 1.000 | 0.500 | 1.000 | paired_seed_level_exploratory |
| fgbm | Collision (%) | 5 | 4.000 | 0.000 | 8.000 | 1.000 | 0.500 | 1.000 | paired_seed_level_exploratory |
| llm_only | Collision (%) | 5 | 4.000 | 0.000 | 8.000 | 1.000 | 0.500 | 1.000 | paired_seed_level_exploratory |
| random | Collision (%) | 5 | -2.000 | -8.000 | 4.000 | -0.333 | 1.000 | 1.000 | paired_seed_level_exploratory |
| search_only | Collision (%) | 5 | 4.000 | 0.000 | 8.000 | 1.000 | 0.500 | 1.000 | paired_seed_level_exploratory |
| fgbm | ttc_critical_event_rate_pct | 5 | 0.000 | 0.000 | 0.000 | 0.000 | 1.000 | 1.000 | paired_seed_level_exploratory |
| llm_only | ttc_critical_event_rate_pct | 5 | 0.000 | 0.000 | 0.000 | 0.000 | 1.000 | 1.000 | paired_seed_level_exploratory |
| random | ttc_critical_event_rate_pct | 5 | 0.000 | 0.000 | 0.000 | 0.000 | 1.000 | 1.000 | paired_seed_level_exploratory |
| search_only | ttc_critical_event_rate_pct | 5 | 0.000 | 0.000 | 0.000 | 0.000 | 1.000 | 1.000 | paired_seed_level_exploratory |
| fgbm | minimum_distance_violation_rate_pct | 5 | -4.000 | -8.000 | 0.000 | -1.000 | 0.500 | 1.000 | paired_seed_level_exploratory |
| llm_only | minimum_distance_violation_rate_pct | 5 | -4.000 | -8.000 | 0.000 | -1.000 | 0.500 | 1.000 | paired_seed_level_exploratory |
| random | minimum_distance_violation_rate_pct | 5 | 2.000 | -4.000 | 8.000 | 0.333 | 1.000 | 1.000 | paired_seed_level_exploratory |
| search_only | minimum_distance_violation_rate_pct | 5 | -4.000 | -8.000 | 0.000 | -1.000 | 0.500 | 1.000 | paired_seed_level_exploratory |
| fgbm | Safety violation (%) | 5 | 0.000 | 0.000 | 0.000 | 0.000 | 1.000 | 1.000 | paired_seed_level_exploratory |
| llm_only | Safety violation (%) | 5 | 0.000 | 0.000 | 0.000 | 0.000 | 1.000 | 1.000 | paired_seed_level_exploratory |
| random | Safety violation (%) | 5 | 0.000 | 0.000 | 0.000 | 0.000 | 1.000 | 1.000 | paired_seed_level_exploratory |
| search_only | Safety violation (%) | 5 | 0.000 | 0.000 | 0.000 | 0.000 | 1.000 | 1.000 | paired_seed_level_exploratory |
| fgbm | Near-critical (%) | 5 | 0.000 | 0.000 | 0.000 | 0.000 | 1.000 | 1.000 | paired_seed_level_exploratory |
| llm_only | Near-critical (%) | 5 | 0.000 | 0.000 | 0.000 | 0.000 | 1.000 | 1.000 | paired_seed_level_exploratory |
| random | Near-critical (%) | 5 | 0.000 | 0.000 | 0.000 | 0.000 | 1.000 | 1.000 | paired_seed_level_exploratory |
| search_only | Near-critical (%) | 5 | 0.000 | 0.000 | 0.000 | 0.000 | 1.000 | 1.000 | paired_seed_level_exploratory |
| fgbm | Mean finite min TTC (s) | 0 | NA | NA | NA | NA | NA | NA | insufficient_independent_seeds |
| llm_only | Mean finite min TTC (s) | 0 | NA | NA | NA | NA | NA | NA | insufficient_independent_seeds |
| random | Mean finite min TTC (s) | 0 | NA | NA | NA | NA | NA | NA | insufficient_independent_seeds |
| search_only | Mean finite min TTC (s) | 0 | NA | NA | NA | NA | NA | NA | insufficient_independent_seeds |
| fgbm | Mean cut-in predicted TTC (s) | 0 | NA | NA | NA | NA | NA | NA | insufficient_independent_seeds |
| llm_only | Mean cut-in predicted TTC (s) | 0 | NA | NA | NA | NA | NA | NA | insufficient_independent_seeds |
| random | Mean cut-in predicted TTC (s) | 0 | NA | NA | NA | NA | NA | NA | insufficient_independent_seeds |
| search_only | Mean cut-in predicted TTC (s) | 0 | NA | NA | NA | NA | NA | NA | insufficient_independent_seeds |
| fgbm | Mean min distance (m) | 5 | -0.006 | -0.015 | 0.001 | -0.600 | 0.312 | 1.000 | paired_seed_level_exploratory |
| llm_only | Mean min distance (m) | 5 | -0.001 | -0.010 | 0.006 | 0.200 | 0.812 | 1.000 | paired_seed_level_exploratory |
| random | Mean min distance (m) | 5 | -0.002 | -0.015 | 0.006 | 0.200 | 0.812 | 1.000 | paired_seed_level_exploratory |
| search_only | Mean min distance (m) | 5 | 0.055 | -0.015 | 0.181 | -0.333 | 0.625 | 1.000 | paired_seed_level_exploratory |
| fgbm | Redundancy (%) | 5 | 2.000 | 0.000 | 6.000 | 1.000 | 1.000 | 1.000 | paired_seed_level_exploratory |
| llm_only | Redundancy (%) | 5 | -26.000 | -36.000 | -16.000 | -1.000 | 0.062 | 0.250 | paired_seed_level_exploratory |
| random | Redundancy (%) | 5 | 2.000 | 0.000 | 6.000 | 1.000 | 1.000 | 1.000 | paired_seed_level_exploratory |
| search_only | Redundancy (%) | 5 | -4.000 | -18.000 | 6.000 | -0.333 | 1.000 | 1.000 | paired_seed_level_exploratory |
| fgbm | Invalid attempts (%) | 5 | 0.000 | 0.000 | 0.000 | 0.000 | 1.000 | 1.000 | paired_seed_level_exploratory |
| llm_only | Invalid attempts (%) | 5 | 0.000 | 0.000 | 0.000 | 0.000 | 1.000 | 1.000 | paired_seed_level_exploratory |
| random | Invalid attempts (%) | 5 | 0.000 | 0.000 | 0.000 | 0.000 | 1.000 | 1.000 | paired_seed_level_exploratory |
| search_only | Invalid attempts (%) | 5 | 0.000 | 0.000 | 0.000 | 0.000 | 1.000 | 1.000 | paired_seed_level_exploratory |
| fgbm | Diversity (normalized L1) | 5 | 0.094 | 0.052 | 0.129 | 1.000 | 0.062 | 0.250 | paired_seed_level_exploratory |
| llm_only | Diversity (normalized L1) | 5 | 0.154 | 0.123 | 0.176 | 1.000 | 0.062 | 0.250 | paired_seed_level_exploratory |
| random | Diversity (normalized L1) | 5 | -0.076 | -0.114 | -0.038 | -1.000 | 0.062 | 0.250 | paired_seed_level_exploratory |
| search_only | Diversity (normalized L1) | 5 | 0.212 | 0.188 | 0.237 | 1.000 | 0.062 | 0.250 | paired_seed_level_exploratory |
| fgbm | Validity among CARLA-completed (%) | 5 | 0.000 | 0.000 | 0.000 | 0.000 | 1.000 | 1.000 | paired_seed_level_exploratory |
| llm_only | Validity among CARLA-completed (%) | 5 | 0.000 | 0.000 | 0.000 | 0.000 | 1.000 | 1.000 | paired_seed_level_exploratory |
| random | Validity among CARLA-completed (%) | 5 | 0.000 | 0.000 | 0.000 | 0.000 | 1.000 | 1.000 | paired_seed_level_exploratory |
| search_only | Validity among CARLA-completed (%) | 5 | 0.000 | 0.000 | 0.000 | 0.000 | 1.000 | 1.000 | paired_seed_level_exploratory |
| fgbm | Marginal range coverage (%) | 5 | 30.765 | 22.095 | 38.913 | 1.000 | 0.062 | 0.250 | paired_seed_level_exploratory |
| llm_only | Marginal range coverage (%) | 5 | 42.979 | 35.020 | 48.312 | 1.000 | 0.062 | 0.250 | paired_seed_level_exploratory |
| random | Marginal range coverage (%) | 5 | -12.399 | -20.349 | -4.449 | -0.867 | 0.125 | 0.250 | paired_seed_level_exploratory |
| search_only | Marginal range coverage (%) | 5 | 59.580 | 53.455 | 65.353 | 1.000 | 0.062 | 0.250 | paired_seed_level_exploratory |
| fgbm | CARLA completion (%) | 5 | 0.000 | -5.455 | 5.455 | 0.000 | 1.000 | 1.000 | paired_seed_level_exploratory |
| llm_only | CARLA completion (%) | 5 | 0.000 | -5.455 | 5.455 | 0.000 | 1.000 | 1.000 | paired_seed_level_exploratory |
| random | CARLA completion (%) | 5 | -1.818 | -5.455 | 0.000 | -1.000 | 1.000 | 1.000 | paired_seed_level_exploratory |
| search_only | CARLA completion (%) | 5 | -1.818 | -5.455 | 0.000 | -1.000 | 1.000 | 1.000 | paired_seed_level_exploratory |
| fgbm | Valid completion (%) | 5 | 0.000 | -5.455 | 5.455 | 0.000 | 1.000 | 1.000 | paired_seed_level_exploratory |
| llm_only | Valid completion (%) | 5 | 0.000 | -5.455 | 5.455 | 0.000 | 1.000 | 1.000 | paired_seed_level_exploratory |
| random | Valid completion (%) | 5 | -1.818 | -5.455 | 0.000 | -1.000 | 1.000 | 1.000 | paired_seed_level_exploratory |
| search_only | Valid completion (%) | 5 | -1.818 | -5.455 | 0.000 | -1.000 | 1.000 | 1.000 | paired_seed_level_exploratory |
| fgbm | Generation time (s/attempt) | 5 | 145.800 | -5.727 | 442.745 | 0.200 | 0.812 | 0.812 | paired_seed_level_exploratory |
| llm_only | Generation time (s/attempt) | 5 | 157.557 | 9.246 | 452.630 | 1.000 | 0.062 | 0.250 | paired_seed_level_exploratory |
| random | Generation time (s/attempt) | 5 | 168.937 | 21.265 | 463.512 | 1.000 | 0.062 | 0.250 | paired_seed_level_exploratory |
| search_only | Generation time (s/attempt) | 5 | 168.937 | 21.265 | 463.512 | 1.000 | 0.062 | 0.250 | paired_seed_level_exploratory |
| fgbm | CARLA time (s/run) | 5 | 2.325 | -0.106 | 6.314 | 0.467 | 0.438 | 1.000 | paired_seed_level_exploratory |
| llm_only | CARLA time (s/run) | 5 | 0.468 | -1.724 | 3.554 | -0.333 | 0.625 | 1.000 | paired_seed_level_exploratory |
| random | CARLA time (s/run) | 5 | 1.849 | -1.533 | 7.551 | 0.067 | 1.000 | 1.000 | paired_seed_level_exploratory |
| search_only | CARLA time (s/run) | 5 | 1.438 | -1.467 | 6.267 | -0.333 | 0.625 | 1.000 | paired_seed_level_exploratory |
| fgbm | LLM retry rate (%) | 5 | 4.000 | 0.000 | 8.000 | 1.000 | 0.500 | 1.000 | paired_seed_level_exploratory |
| llm_only | LLM retry rate (%) | 5 | -4.000 | -14.000 | 4.000 | -0.500 | 0.750 | 1.000 | paired_seed_level_exploratory |
| random | LLM retry rate (%) | 5 | 4.000 | 0.000 | 8.000 | 1.000 | 0.500 | 1.000 | paired_seed_level_exploratory |
| search_only | LLM retry rate (%) | 5 | 4.000 | 0.000 | 8.000 | 1.000 | 0.500 | 1.000 | paired_seed_level_exploratory |
| fgbm | Fallback use (%) | 5 | -64.727 | -70.000 | -56.727 | -1.000 | 0.062 | 0.250 | paired_seed_level_exploratory |
| llm_only | Fallback use (%) | 5 | 0.000 | 0.000 | 0.000 | 0.000 | 1.000 | 1.000 | paired_seed_level_exploratory |
| random | Fallback use (%) | 5 | 0.000 | 0.000 | 0.000 | 0.000 | 1.000 | 1.000 | paired_seed_level_exploratory |
| search_only | Fallback use (%) | 5 | 0.000 | 0.000 | 0.000 | 0.000 | 1.000 | 1.000 | paired_seed_level_exploratory |

No composite score or superiority claim is made. Critical discovery can be desirable for a validation generator; collision rate describes scenario severity and is not stand-alone evidence of generator quality or operational danger. The complete comparison table is `processed/statistical_comparison.csv`.

## Figures

Figures are exported at 300 dpi as PNG and as vector PDF. Seed-level uncertainty plots resample independent seeds. Run-level TTC and distance plots are descriptive and retain the clustered-seed caveat. Captions are in `figures/figure_captions.md`.

- `figures/average_generation_time_s.pdf`
- `figures/average_generation_time_s.png`
- `figures/average_simulation_runtime_s.pdf`
- `figures/average_simulation_runtime_s.png`
- `figures/carla_simulation_completion_rate_pct.pdf`
- `figures/carla_simulation_completion_rate_pct.png`
- `figures/collision_rate_pct.pdf`
- `figures/collision_rate_pct.png`
- `figures/critical_discovery_across_seeds.pdf`
- `figures/critical_discovery_across_seeds.png`
- `figures/critical_scenario_rate_pct.pdf`
- `figures/critical_scenario_rate_pct.png`
- `figures/fallback_use_rate_pct.pdf`
- `figures/fallback_use_rate_pct.png`
- `figures/feedback_guidance_adherence.pdf`
- `figures/feedback_guidance_adherence.png`
- `figures/llm_retry_rate_pct.pdf`
- `figures/llm_retry_rate_pct.png`
- `figures/mean_min_distance_m.pdf`
- `figures/mean_min_distance_m.png`
- `figures/mean_min_ttc_s.pdf`
- `figures/mean_min_ttc_s.png`
- `figures/near_critical_rate_pct.pdf`
- `figures/near_critical_rate_pct.png`
- `figures/overall_method_comparison.pdf`
- `figures/overall_method_comparison.png`
- `figures/parameter_space_coverage_pct.pdf`
- `figures/parameter_space_coverage_pct.png`
- `figures/parameter_space_diversity.pdf`
- `figures/parameter_space_diversity.png`
- `figures/redundancy_rate_pct.pdf`
- `figures/redundancy_rate_pct.png`
- `figures/safety_violation_rate_pct.pdf`
- `figures/safety_violation_rate_pct.png`
- `figures/scenario_minimum_distance.pdf`
- `figures/scenario_minimum_distance.png`
- `figures/scenario_minimum_ttc.pdf`
- `figures/scenario_minimum_ttc.png`
- `figures/scenario_validity_rate_pct.pdf`
- `figures/scenario_validity_rate_pct.png`
- `figures/simulation_completion_rate_pct.pdf`
- `figures/simulation_completion_rate_pct.png`

## Limitations

- Five independent seeds are a small sample; non-significance does not establish equivalence.
- LLM sampling determinism is not guaranteed by the frozen configuration.
- Generation-time means are sensitive to the longest recorded attempt noted above.
- Marginal range coverage is not a measure of joint-space density or semantic diversity.
- Precision/recall/F1 require independent ground truth and a prediction task, which are absent.
- Feedback adherence and post-feedback outcomes are observational and cannot establish causality.
- These scenario-discovery measurements do not certify an AV controller's operational safety.

## Main generated data files

- `raw/final_experiment_master.csv` — all 250 simulation records.
- `processed/method_comparison.csv` — pooled method-level metrics and denominators.
- `processed/method_seed_summary.csv` — mean and 95% CI by method across seeds.
- `processed/seed_level_metrics.csv` — individual seed/method metrics.
- `processed/seed_descriptive_statistics.csv` — mean, median, SD, and bootstrap CI.
- `processed/parameter_space_coverage.csv` — per-seed marginal coverage values.
- `processed/feedback_effectiveness.csv` — per-seed feedback process indicators.
- `processed/statistical_comparison.csv` — all paired tests, effect sizes, and adjusted p-values.
