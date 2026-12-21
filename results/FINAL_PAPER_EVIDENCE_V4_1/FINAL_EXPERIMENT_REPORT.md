# Final six-method experiment report

## Outcome

The frozen continuation reached **90/90 valid completed CARLA simulations**: six methods, seeds 9501–9505, and exactly three valid completions in each of the 30 method–seed cells. Each seed contributes 18 valid runs. The 90 completed scenario IDs are unique. No seventh method was included.

The continuation began from the preserved 51/90 checkpoint and addressed only the 39 missing valid completions. Seed 9503's original start-only G2V attempt was durably marked interrupted with null measurements; it remains in the attempt log and is not counted as a completion. Existing evidence was not combined with a new experiment or overwritten as raw data. New raw snapshots are in [raw_final_baselines/](./raw_final_baselines/) and [raw_final_g2v_v4_1/](./raw_final_g2v_v4_1/).

The 39-run shortfall at continuation was exactly: G2V-V4.1/seed 9503 (3), all six methods/seed 9504 (18), and all six methods/seed 9505 (18). No completed method–seed cell was rerun to fill the shortfall.

## Pooled results

| Method | Valid completions | Outer attempts | Valid yield | Collisions | Critical discoveries | Generation failures | Interrupted attempts |
|---|---:|---:|---:|---:|---:|---:|---:|
| Random | 15/15 | 15 | 100.0% | 8/15 (53.3%) | 9/15 (60.0%) | 0 | 0 |
| Search-only | 15/15 | 15 | 100.0% | 6/15 (40.0%) | 6/15 (40.0%) | 0 | 0 |
| Independent LLM | 15/15 | 23 | 65.2% | 13/15 (86.7%) | 13/15 (86.7%) | 8 | 0 |
| Scenic-inspired DSL | 15/15 | 19 | 78.9% | 12/15 (80.0%) | 12/15 (80.0%) | 4 | 0 |
| ChatScene-inspired | 15/15 | 17 | 88.2% | 12/15 (80.0%) | 12/15 (80.0%) | 2 | 0 |
| Proposed G2V-V4.1 | 15/15 | 16 | 93.8% | 9/15 (60.0%) | 9/15 (60.0%) | 0 | 1 |

Critical discovery is collision OR finite per-run minimum TTC below 1.0 s, using all valid completed simulations as denominator. The G2V interruption is excluded from outcome denominators but included in attempt/reliability counts. Baseline generation failures total 14. G2V had 75 recorded LLM requests and responses, no request failures, 27 retry requests, and 39 rejected responses (38 joint-feasibility rejections and one scenario-configuration rejection). Retry requests and rejected responses are distinct events.

## Safety and maneuver outcomes

G2V had 9/15 collision-flagged runs (60.0%) and 9/15 critical discoveries (60.0%). Per-run minimum TTC was finite in 10/15 runs; the pooled mean of those finite minima was 2.501 s. Three of the 10 finite observations were below 1.0 s and seven were below 2.0 s. The remaining five TTC values are unavailable, not zero. Minimum center distance was finite in all 15 runs: 9/15 were below the frozen 8.0 m threshold, with pooled mean 8.665 m, median 4.567 m, and minimum 2.614 m. The shared safety verifier classified 9 runs as violations and 6 as passes among the 15 evaluable runs.

Seven of the 15 G2V CARLA-completed simulations did not complete the cut-in maneuver. They remain valid completed simulations under the frozen simulation-completion rule, but are not described as completed safe maneuvers. Cut-in TTC is available in 9/15; missing or incomplete maneuvers remain separately identified. No missing TTC, distance, speed, or timing value was imputed.

The frozen executed-scenario feasibility formula was independently applied to recorded parameters for every completed simulation: predicted gap is `initial_distance_m + ((npc_speed_kmh - ego_speed_kmh) / 3.6) * cut_in_time_s`, and feasibility requires a strict gap greater than 2.0 m. All 90 parameter sets were evaluable and each method had 0/15 executed-scenario feasibility violations. This outcome metric is distinct from candidate-level rejection: G2V rejected 38 infeasible responses; comparable baseline proposal-rejection traces are unavailable.

## Generation, execution, and diversity

All six methods met the same 3-per-seed target. G2V's valid yield was 15/16 (93.8%); the extra attempt is the preserved interrupted attempt. G2V generation time is N/A because per-request/attempt duration was not persisted. Baseline candidate-level feasibility rejection counts are N/A where equivalent traces do not exist. See [GENERATION_RELIABILITY.csv](./GENERATION_RELIABILITY.csv) for the actual recorded execution/generation values and denominators.

All methods produced 15 unique completed scenarios and zero duplicate completed IDs. G2V's mean pairwise normalized L1 parameter distance was 0.3752 and mean marginal parameter-range coverage was 56.29%, the largest observed values among these six methods. These are descriptive results only; the paired comparisons did not establish statistically significant differences after correction.

## Statistical interpretation

The comparison uses paired seed-level observations wherever both methods have comparable evidence. The 315-row analysis covers 63 numeric metrics; 35 unsupported comparisons are marked not estimable. Two-sided exact Wilcoxon signed-rank tests, paired rank-biserial effect sizes, bootstrap confidence intervals, and the frozen per-metric Holm correction are in [STATISTICAL_COMPARISON.csv](./STATISTICAL_COMPARISON.csv). No comparison is significant at Holm-adjusted p < 0.05; the smallest adjusted p-value is 0.3125. With only five seeds, the tests have low power and uncertainty is substantial. Do not claim G2V is statistically superior or best on every metric. The observed collision/critical-discovery rates are mixed: G2V's 60.0% equals Random, exceeds Search-only's 40.0%, and is below Independent LLM (86.7%), Scenic DSL (80.0%), and ChatScene (80.0%).

Classification metrics are N/A: no shared, independent ground-truth labeling task exists across all six methods. Full formulas, units, denominators, missing-value policy, aggregation, and statistical methods are in [FINAL_METRIC_DEFINITIONS.md](./FINAL_METRIC_DEFINITIONS.md). Tables and figures are reproducible from the preserved raw snapshots using [generate_final_evidence.py](./generate_final_evidence.py).

## Runtime incident and limitations

The original seed-9503 interruption followed repeated CARLA streaming connection refusals and a 60-second timeout while destroying actor 252. The Unreal crash context records a game-thread null-read path through skeletal-mesh scene-proxy creation and reflection-capture update. The lower-level trigger of that engine crash remains unknown. The client cleanup correction bounds destruction, stops listeners before actor destruction, and avoids duplicate actor destruction; it is a mitigation, not proof that the engine-level crash is fixed. Subsequent CARLA 0.9.15/Town10HD_Opt stability cycles and the remaining experiment continuation completed without reproducing the streaming failure. Ollama was independently reachable. Details and qualifications are in [CARLA_RUNTIME_DIAGNOSIS_AND_VALIDATION.md](./CARLA_RUNTIME_DIAGNOSIS_AND_VALIDATION.md).

The complete offline suite passed 266 tests after final evidence generation, as recorded in the final integrity audit. Additional limitations are missing G2V generation-duration fields, baseline feasibility traces unavailable for equivalent counting, five-seed statistical power, and seven G2V incomplete maneuvers.

## Authoritative evidence

- Per-seed and pooled tables: `SEED_LEVEL_RESULTS.csv`, `METHOD_COMPARISON.csv`, `SAFETY_METRICS.csv`, `GENERATION_RELIABILITY.csv`, `DIVERSITY_METRICS.csv`.
- Failure and retry records: `FAILURE_AND_RETRY_LOG.csv`.
- Figures: `FINAL_COLLISION_RATES_BY_SEED.png`, `FINAL_COMPLETION_COUNTS_BY_SEED.png`, `FINAL_PARAMETER_DIVERSITY_AND_COVERAGE.png`.
- Protocol and integrity: `FINAL_EXPERIMENT_PROTOCOL.md`, `FINAL_INTEGRITY_AUDIT.md`, `INTEGRITY_CHECKS.json`, `SHA256SUMS.txt`.
