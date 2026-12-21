# G2V-V4 Actual Pilot Trace Audit

## Scope and method

This audit reads the nine completed attempt records and their 2,700 saved CARLA samples in [`attempts.jsonl`](../g2v_v4_pilot/g2v_v4_pilot_20261127T024932Z/attempts.jsonl). No simulator was run and no pilot record was edited. Numeric extrema below come from the saved verifier output and were checked against raw samples. For collision runs, TTC, distance, clearance, and closing-speed extrema use the verifier's pre-collision window (`timestamp_s < first_collision_timestamp`); other runs use the full run.

The verifier's reported `min_bounding_box_clearance_m` is the minimum separating-axis **projection gap in XY**, not the Euclidean boundary distance. The raw sample also saves `bounding_box_euclidean_closest_boundary_distance_m`. Both are distinguished below because they can differ substantially.

## All nine attempts

Parameter order is `(ego speed, NPC speed, initial distance, cut-in time)`. The last column is the structured feedback produced by that attempt for a subsequent cycle.

| Seed/attempt | Parameters | Predicted gap at cut-in | Collision; first event time | Min TTC/status | Min center distance (time) | Min verifier box projection gap (time) | Min Euclidean box boundary distance (time) | Max closing speed (time) | Verification outcome | Feedback |
|---|---|---:|---|---|---|---|---|---|---|---|
| 9401/0 | (45, 30, 25, 4) | 8.333 m | Yes; 6.200 s | 1.103 s / finite | 4.457 m (6.150 s) | 0.000 m (6.150 s) | 0.000 m (6.150 s) | 6.045 m/s (4.400 s) | valid, complete; `CRITICAL`, collision | `collision` |
| 9401/1 | (40, 35, 30, 5) | 23.056 m | No | 3.039 s / finite | 4.865 m (15.000 s) | 0.000598 m (8.500 s) | 0.345 m (15.000 s) | 6.465 m/s (5.450 s) | valid, complete; `NON_CRITICAL`, issue `none` | `near_critical` |
| 9401/2 | (42, 38, 20, 6) | 13.333 m | No | 4.216 s / finite | 5.007 m (15.000 s) | 0.017002 m (1.400 s) | 0.488 m (15.000 s) | 2.710 m/s (1.650 s) | valid, complete; `NON_CRITICAL`, issue `none` | `near_critical` |
| 9402/0 | (50, 35, 20, 4) | 3.333 m | Yes; 5.200 s | 1.065 s / finite | 4.584 m (5.150 s) | 0.000 m (5.150 s) | 0.000 m (5.150 s) | 6.215 m/s (4.400 s) | valid, complete; `CRITICAL`, collision | `collision` |
| 9402/1 | (45, 55, 30, 5) | 43.889 m | No | 1.557 s / finite | 19.210 m (15.000 s) | 0.055717 m (2.600 s) | 14.694 m (15.000 s) | 12.343 m/s (13.450 s) | valid, complete; `NEAR_CRITICAL`, issue `low_ttc`; cut-in **not** completed | `near_critical` |
| 9402/2 | (48, 48, 12, 7) | 12.000 m | No | 8.487 s / finite | 8.832 m (15.000 s) | 0.004752 m (3.850 s) | 4.205 m (2.700 s) | 2.642 m/s (1.150 s) | valid, complete; `NON_CRITICAL`, issue `none` | `too_safe` |
| 9403/0 | (45, 30, 25, 5) | 4.167 m | Yes; 6.150 s | 1.042 s / finite | 4.627 m (6.100 s) | 0.000 m (6.100 s) | 0.000 m (6.100 s) | 6.115 m/s (5.400 s) | valid, complete; `CRITICAL`, collision | `collision` |
| 9403/1 | (42, 57, 30, 3) | 42.500 m | No | 2.550 s / finite | 26.091 m (3.850 s) | 0.018058 m (7.200 s) | 21.167 m (3.900 s) | 11.628 m/s (13.050 s) | valid, complete; `NON_CRITICAL`, issue `none`; cut-in **not** completed | `too_safe` |
| 9403/2 | (48, 54, 22, 4.5) | 29.500 m | No | 1.163 s / finite | 15.181 m (15.000 s) | 0.038169 m (7.050 s) | 10.664 m (15.000 s) | 13.060 m/s (13.950 s) | valid, complete; `NEAR_CRITICAL`, issue `low_ttc`; cut-in **not** completed | `near_critical` |

All nine CARLA executions completed, all nine `SafetyResult` records say `valid=true` and `simulation_completed=true`, and all nine TTC statuses are `finite`. Three records have `cut_in_completed=false`; these remain verifier-valid in the raw data. Their maneuver status is `failed`, with the saved reason “No unique compatible successor exists on the target lane.”

The `predicted gap at cut-in` column is the V4 hard-gate formula applied to the selected parameters, not a measured CARLA gap. All nine pass the configured strict `> 2.0 m` check. The three collisions at predicted gaps 8.333, 3.333, and 4.167 m demonstrate that this kinematic feasibility condition is not a collision-safety guarantee.

## Previous and next scenario trace

The first attempt of each seed has no previous outcome. For the other six attempts, the selected scenario immediately before it is the previous scenario and its structured feedback is the feedback supplied for the new generation cycle:

| Seed transition | Previous outcome | Recorded guidance | Next selected parameters | Direction check |
|---|---|---|---|---|
| 9401/0 → 9401/1 | Collision; TTC 1.103 s | Increase `initial_distance_m` | (40, 35, 30, 5), gap 25 → 30 | Aligned |
| 9401/1 → 9401/2 | Near-critical due to 4.865 m minimum distance (TTC 3.039 s) | Increase `cut_in_time_s` | (42, 38, 20, 6), time 5 → 6 | Aligned |
| 9402/0 → 9402/1 | Collision; TTC 1.065 s | Increase `initial_distance_m` | (45, 55, 30, 5), gap 20 → 30 | Aligned |
| 9402/1 → 9402/2 | Near-critical; TTC 1.557 s; maneuver failed | Increase `cut_in_time_s` | (48, 48, 12, 7), time 5 → 7 | Aligned |
| 9403/0 → 9403/1 | Collision; TTC 1.042 s | Increase `initial_distance_m` | (42, 57, 30, 3), gap 25 → 30 | Aligned |
| 9403/1 → 9403/2 | `too_safe`; TTC 2.550 s; maneuver failed | Decrease `initial_distance_m` | (48, 54, 22, 4.5), gap 30 → 22 | Aligned |

These six observed parameter changes are consistent with the direction in the prior feedback. They do not prove the LLM received or followed an exact prompt string: per-request prompt text was not persisted, and multiple parameters changed between adjacent scenarios.

## Collision events: confirmed evidence

Each collision run records the NPC as `vehicle.audi.tt`; the first raw collision callback timestamp agrees with the verifier collision timestamp. The callback lists contain repeated contact callbacks through the end of each run, not that many distinct collision episodes:

| Run | First collision timestamp | Callback records | Last callback timestamp | Sample immediately before first callback |
|---|---:|---:|---:|---|
| 9401/0 | 6.200000 s | 173 | 15.000000 s | 6.150000 s; boxes overlapping; both lane IDs 1; cut-in completed |
| 9402/0 | 5.200000 s | 192 | 15.000000 s | 5.150000 s; boxes overlapping; both lane IDs 1; cut-in completed |
| 9403/0 | 6.150000 s | 173 | 15.000000 s | 6.100000 s; boxes overlapping; both lane IDs 1; cut-in completed |

The pre-event samples confirm recorded XY bounding-box overlap and very small center separation just before the CARLA collision callback. This is direct evidence of contact/overlap in the logged geometry, not an inference about a particular controller, route, or LLM decision. All three scenarios passed the separate start-state feasibility check. That check uses constant-speed initial parameters and does not model the full vehicle trajectory.

## Five minimum-distance violations

The V3-aligned distance threshold is `< 8.0 m`. The five records are the three collision runs plus two non-collision runs, both in seed 9401:

- **9401/0, 9402/0, 9403/0:** 4.457, 4.584, and 4.627 m respectively, one 0.05 s sample before the first collision callback. Raw samples report box overlap at those points.
- **9401/1:** 4.865 m at the 15.000 s simulation endpoint. No collision callback and no XY box overlap are recorded. The minimum Euclidean boundary distance over the saved samples is 0.345 m at that endpoint.
- **9401/2:** 5.007 m at the 15.000 s endpoint. No collision callback and no XY box overlap are recorded. The minimum Euclidean boundary distance is 0.488 m at that endpoint.

For the two non-collision violations, the samples substantiate close, non-overlapping vehicle footprints. They do not establish why the vehicles ended close or that a collision would have followed.

## Bounding-box metric interpretation

The raw field used by the verifier as `min_bounding_box_clearance_m` is `minimum_separating_axis_projection_gap_xy`. It is not the independent Euclidean closest-boundary field. For example, in 9401/1 the smallest projection gap is 0.000598 m at 8.5 s, while Euclidean boundary separation at that same sample is 9.353 m; the actual minimum Euclidean boundary separation over the run is 0.345 m at 15 s. For 9401/2 the corresponding values are 0.0170 m projection versus 13.904 m Euclidean at 1.4 s, with a 0.488 m Euclidean minimum at 15 s.

Thus, quoting the verifier projection-gap minimum alone as “physical clearance” would be misleading. The raw samples preserve both measures; do not rewrite the V3-aligned metric definition or substitute a value after observing the pilot.

## Evidence limits

The selected scenario, complete sample stream, collision events, verifier outcome, and feedback are preserved. Rejected LLM proposals do **not** preserve their raw response or parameter values. Their exact parameter vectors cannot be reconstructed from their scalar feasibility gap alone; see [`G2V_V4_GENERATION_FAILURE_ANALYSIS.md`](./G2V_V4_GENERATION_FAILURE_ANALYSIS.md). Actual prompts were also not saved; the prompt-construction path is inspected in [`src/g2v_v4/generation.py`](../../src/g2v_v4/generation.py) and [`src/llm/prompts.py`](../../src/llm/prompts.py).

