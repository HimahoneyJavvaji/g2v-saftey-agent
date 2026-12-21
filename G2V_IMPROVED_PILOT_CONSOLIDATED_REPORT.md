# Improved G2V Feasibility Pilot — Consolidated Report

## Outcome

The three approved pilot runs finished with all attempt budgets exhausted. The run IDs, methods, seeds, and configuration matched the approved pilot; no confirmatory experiment was launched.

| Pilot seed | Experiment ID | Attempts | Valid CARLA completions | Target |
|---|---|---:|---:|---:|
| 9101 | `g2v_improved_pilot_9101` | 30 | 0 | 18 |
| 9102 | `g2v_improved_pilot_9102` | 30 | 0 | 18 |
| 9103 | `g2v_improved_pilot_9103` | 30 | 0 | 18 |
| **Total** | | **90** | **0** | **54** |

No method/seed combination reached its target of three valid completions. All 18 combinations used exactly five attempts (indices 0–4), respecting the ceiling. This is a feasibility-pilot failure, not a completed simulation comparison.

## Completion and failure accounting

Each cell below is `attempts / valid CARLA completions`. Every method/seed combination recorded `5 / 0`.

| Method | Seed 9101 | Seed 9102 | Seed 9103 | Total |
|---|---:|---:|---:|---:|
| Random | 5 / 0 | 5 / 0 | 5 / 0 | 15 / 0 |
| Search-only | 5 / 0 | 5 / 0 | 5 / 0 | 15 / 0 |
| Independent LLM | 5 / 0 | 5 / 0 | 5 / 0 | 15 / 0 |
| LLM + Scenic-inspired DSL | 5 / 0 | 5 / 0 | 5 / 0 | 15 / 0 |
| ChatScene-inspired | 5 / 0 | 5 / 0 | 5 / 0 | 15 / 0 |
| Proposed G2V | 5 / 0 | 5 / 0 | 5 / 0 | 15 / 0 |

All **90 attempts** were recorded as `simulation_failed`, category `no_feasible_spawn_pairs`. This occurred before actor spawning and before a scenario could be executed:

- Generation failures: **0** recorded. The selected-scenario records exist for all 90 attempts; Independent LLM, Scenic-inspired DSL, and G2V report generation success on all 15 of their attempts each.
- Spawn-pair feasibility failures: **90**.
- CARLA scenario execution failures after actor spawning: **0**.
- Valid CARLA completions: **0**.

The failures are consistent across methods and all three seeds, indicating a shared map/constraint/pool-construction blocker rather than a failure isolated to a generation method. This pilot does not establish that the generated scenarios themselves would execute successfully.

## Spawn-pool consistency

The effective configuration was common across the runs: CARLA 0.9.15, `Town10HD_Opt`, cut-in scenarios, 15-second duration, the approved parameter bounds and safety thresholds, and the same six methods. Attempt-detail records also confirm a common deterministic `run_seed` across methods at each matching attempt index for each master seed.

Pool construction examined 155 spawn points in each attempt and returned **zero valid pairs**. Every attempt recorded the same diagnostics:

| Diagnostic | Count per attempt |
|---|---:|
| Spawn points examined | 155 |
| Valid spawn pairs | 0 |
| Rejected: adjacent lane or NPC route unavailable | 142 |
| Rejected: route infeasible | 13 |

The most frequent recorded reason was inability to resolve a same-section NPC waypoint ahead of the ego. Other rejected routes terminated or branched before the cut-in maneuver.

Because pool construction failed before producing a pool, no pool ID or fingerprint was available. All three metadata files have an empty `spawn_pair_pools` mapping, and no `spawn_pair_pool.json` was created. Therefore, a matching pool fingerprint across seeds/methods **cannot be claimed or checked**; the recorded evidence is that the shared pool builder and constraints failed identically before a pool existed. This is not a fingerprint mismatch.

## Generation time

Generation time is the mean over the 15 attempt-level `generation_time_s` values per method; it excludes CARLA execution, which did not occur. Values are in seconds.

| Method | Mean | Median | Range |
|---|---:|---:|---:|
| Random | 0.004 | 0.004 | 0.004–0.005 |
| Search-only | 0.007 | 0.007 | 0.006–0.008 |
| Independent LLM | 11.682 | 10.088 | 9.622–23.183 |
| LLM + Scenic-inspired DSL | 9.961 | 9.857 | 9.452–10.630 |
| ChatScene-inspired | 0.004 | 0.004 | 0.004–0.004 |
| Proposed G2V | 41.343 | 43.342 | 31.704–44.979 |

G2V persisted 45 candidate records and 15 candidate-selection records (three candidates per attempt). These are generation-time observations only; no safety-verification results were produced.

## Verification feedback and method isolation

- **Proposed G2V:** all 15 attempts have candidate-generation and candidate-selection traces. None has verification-derived feedback in `feedback_used`, because no scenario reached execution or safety verification. Collision, finite TTC, minimum-distance, and safety-diagnosis feedback were therefore unavailable. The approved closed loop was not exercised end-to-end.
- **Other five methods:** all 75 attempt traces have empty `feedback_used`; no G2V verification feedback was passed to a baseline.
- All 90 attempts have unique `run_id` values. All 90 selected scenario records have unique scenario IDs. These are generated scenario records only, not executed simulations.

## TTC and other simulation metrics

There are no result rows and no valid completed simulations. Consequently, the finite-TTC observation count is **0**, and TTC missingness/statistics are **not measurable** for this pilot. Missing TTC is not zero TTC. Collision rate, minimum inter-vehicle distance, critical-scenario discovery, and other completed-run metrics likewise have no simulation denominator and are not reported as zero-valued outcomes.

## Preservation and artifacts

The pilot used the approved configuration (`config/pilot_g2v_improved.yaml`) and the three approved IDs only. No source, configuration, historical result, or historical report was changed. The historical `results/raw` + `results/processed` tree remains at **1,294 files**, with the original tree SHA-256:

`97dd21c9bca069eb749527dace5404ecedd4385541d1959b445275affcd13853`

The three new attempt logs and detail directories are preserved at:

- `results/raw/g2v_improved_pilot_9101/`
- `results/raw/g2v_improved_pilot_9102/`
- `results/raw/g2v_improved_pilot_9103/`

Each directory contains 30 attempts, 30 `started` plus 30 `finished` event records, and attempt-level details; none contains a completed `results.csv`.

## Conclusion

The approved pilot is complete, but it yielded **0/54** target simulations because the shared Town10HD_Opt spawn-pair feasibility validator found no usable ego/NPC pair. No metric-based comparison or G2V safety-feedback claim can be made from these runs. Stop here for review; do not launch a confirmatory experiment or retry with changed settings without approval.
