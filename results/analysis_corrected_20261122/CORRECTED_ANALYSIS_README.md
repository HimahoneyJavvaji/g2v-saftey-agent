# Corrected final-analysis supplement

This supplement accompanies `FINAL_EXPERIMENT_REPORT.md` and `STATISTICAL_ANALYSIS_REPORT.md`. It is generated from the frozen final-seed artifacts using the collision-safe analysis outputs. It does not modify source experiment directories or source code.

## Dataset coverage and attempts

The analysis contains 250 result rows: 5 methods x 5 master seeds (4101-4105) x 10 valid completed runs. The persisted attempt log has 253 rows. Per method, valid completed runs are 50 each; attempts are random=50, search_only=50, llm_only=51, proposed=51, fgbm=51. Three attempts did not produce completed result rows. No CARLA simulation was run to create this analysis.

## Collision outcomes and missing pre-collision measurements

There are five unique collision runs: 3/50 random (6%) and 2/50 proposed (4%); other methods have 0/50. Collision is counted once per unique run, not per sensor callback. The five historical per-run JSON artifacts have no confirmed collision callback timestamps, so the corrected pipeline cannot select strictly pre-collision samples for those runs. Their pre-collision projected TTC, cut-in TTC, centre distance, and bounding-box clearance are therefore unavailable, not zero; no contaminated post-collision safety sample is substituted.

Affected run IDs: `final_seed_4101-proposed-5`, `final_seed_4102-random-4`, `final_seed_4103-random-4`, `final_seed_4103-proposed-4`, and `final_seed_4105-random-3`.

No callback arrays are present in the 250 historical run artifacts. Thus the collision callback total is **unknown** (the observed count of records is zero, not the number of callback events), and the number of collision episodes is **not calculated** because no defensible grouping rule is defined.

## Safety metric availability and values

| Method | Collision runs | Critical discovery | Finite projected TTC runs (N) | Mean finite projected TTC (s) | Finite cut-in TTC runs (N) | Mean cut-in TTC (s) | Finite centre-distance runs (N) | Mean min centre distance (m) | Finite bbox-clearance runs (N) | Mean bbox clearance (m) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| random | 3/50 | 6.0% | 4 | 33.967 | 0 | NA | 47 | 4.007 | 0 | NA |
| search_only | 0/50 | 0.0% | 0 | NA | 0 | NA | 50 | 3.950 | 0 | NA |
| llm_only | 0/50 | 0.0% | 0 | NA | 0 | NA | 50 | 4.005 | 0 | NA |
| proposed | 2/50 | 4.0% | 1 | 3.943 | 0 | NA | 48 | 4.004 | 0 | NA |
| fgbm | 0/50 | 0.0% | 0 | NA | 0 | NA | 50 | 4.011 | 0 | NA |

The finite projected-TTC observations are 4 random and 1 proposed; none of those five values is below the frozen 1.0 s critical threshold. The five collision runs account for the critical discovery counts (3 random, 2 proposed). Cut-in TTC and bounding-box clearance have no finite observations in this historical final-seed dataset. Centre-distance means exclude the 5 collision runs with unconfirmed event times.

The safety-violation rate is 100% in every method under the frozen rule (collision OR TTC < 1.0 s OR minimum centre distance < 8.0 m). This is a thresholded scenario outcome, not evidence that the tested system is safe or unsafe in general.

## Metric definitions and sample sizes

`metric_sample_sizes.csv` gives a method-by-metric long table with observed N, denominator N, unit of analysis, and availability notes. Rates use their stated full run/attempt denominators. TTC and geometry means use only finite measurements; no missing value is imputed. Diversity and marginal coverage are summarized at the five-seed level from 10 runs per seed/method. Collision callbacks are unavailable and episodes are not calculated.

Critical-scenario discovery is `collision OR finite minimum projected TTC < 1.0 s`, divided by 50 valid completed runs per method. Collision rate is collision runs divided by valid completed runs. Safety violation is `collision OR TTC < 1.0 s OR minimum centre distance < 8.0 m`. Projected TTC is the per-run minimum finite projected longitudinal TTC; cut-in TTC is kept separate. Diversity is normalized pairwise L1 distance over the configured parameter coordinates. Coverage is mean marginal min-to-max range coverage, not joint parameter-space volume.

## Statistical interpretation

The independent unit is master seed (N=5), not the 250 scenario rows. Paired two-sided exact Wilcoxon tests and bootstrap 95% paired-difference intervals use seed-level summaries when paired observations exist; Holm correction is across the four baselines within each metric. No Holm-adjusted comparison is significant (0/80; minimum adjusted p=0.25). Diversity, redundancy, and marginal coverage have raw p=0.0625 for several comparisons but Holm-adjusted p=0.25. TTC comparisons have zero paired seeds because finite seed-level TTC summaries do not overlap across methods. Five seeds provide limited inferential power; results are exploratory and do not establish superiority.

## Generated artifacts

- `processed/method_comparison.csv`: overall method summaries.
- `processed/seed_level_metrics.csv`: seed-level outcomes and counts.
- `processed/statistical_comparison.csv`: paired tests, confidence intervals, effect sizes, and Holm-adjusted p-values.
- `metric_sample_sizes.csv`: per-method sample sizes and denominators for each metric.
- `figures/safety_metric_summary.png`: seed-level projected TTC and centre-distance summaries; unavailable cut-in TTC and bounding-box clearance are explicitly marked.
- `figures/safety_metric_availability.png`: finite measurement availability (zeros are explicitly labeled as no measurements).
- `figures/`: publication-quality PNG and PDF plots generated by the analysis pipeline.
