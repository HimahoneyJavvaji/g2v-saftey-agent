# Final Experiment Protocol V3

**Protocol date:** 2026-11-26

**Status:** prepared for review; no experiment has been launched

**Frozen implementation snapshot:** `backups/g2v_post_selection_correction_v3_20261126T131015Z`

**Prelaunch snapshot:** `backups/g2v_final_v3_prelaunch_20261126T141440Z`

**V3 calibration evidence:** [THREE_SEED_PILOT_REPORT.md](./THREE_SEED_PILOT_REPORT.md)

## Objective

Execute one fresh, six-method Town10HD_Opt cut-in comparison under the frozen V3 implementation. The calibration and holdout 4201–4208 runs are not used in this analysis.

## Frozen experiment conditions

- CARLA 0.9.15
- Town10HD_Opt
- Spawn-pool identity `ebfd6786fd22c391`
- Fixed delta 0.05 s
- Tesla Model 3 ego and Audi TT NPC
- Low traffic and clear weather
- Ego lane 1, NPC lane 2
- 15-second simulation duration
- Ego speed 20–60 km/h
- NPC speed 15–60 km/h
- Initial distance 5–40 m
- Cut-in time 2–8 s
- Strict feasibility: `initial_distance_m + ((npc_speed_kmh - ego_speed_kmh) / 3.6) * cut_in_time_s > 2.0`
- Maximum three candidate proposals per outer attempt
- Maximum five outer attempt indices per method/master seed
- Target three valid CARLA completions
- Same safety thresholds and verifier for all methods

## Frozen implementation hashes

- Config: `4960d3b9248baebdd94eb6d418f4f56b83fdfafcdfc8ce895d305417d99bc808`
- Feasibility: `f5a214f1ef9cf5babef37cbb88305b7181989d17bbcd80a531a17f3bfaf238ee`
- Feedback generator: `b02f1f40a2a13c81222770ff838c67c3059cf772f7739000807bc767dc8c3d27`
- Runner: `b577834e81f4df0784ca2fb98e9155c37d6ca45cca0d2f6f4e89a1aad1c0ef4d`
- LLM generator: `218d4fc3d636838a358a2afc1fba8c2163e440edcf5e0d001a4eba08946d67e6`

## Active methods

1. Random
2. Search-only
3. Independent LLM
4. LLM + Scenic-inspired DSL
5. ChatScene-inspired
6. Proposed G2V

FGBM remains absent from the active runner and final analysis.

## Fresh seed allocation

Use final seeds 4301–4330 and the exact IDs in [FINAL_SEED_ALLOCATION.csv](./FINAL_SEED_ALLOCATION.csv). These seeds and directories were checked and were unused. They are not 4201–4208 or 9115–9117.

Each seed is role `final_v3` or the project-supported final role? The project currently supports `development`, `pilot`, and `holdout`. For execution, use `--experiment-role holdout` only if the configuration group is expanded and revalidated. Alternatively use the existing holdout range 4201–4230 with fresh 4301-4330 not assigned as holdout? Do not invent role.

Preregister the project-supported role as `pilot` only if final seeds are placed in the pilot group. The current config pilot range is 9111–9117 and holdout range 4201–4230. Therefore 4301–4330 are not currently valid until the configuration's seed-role map is formally frozen and reviewed. No such configuration change is made here.

## Primary endpoint

Per valid completed scenario:

`critical = collision OR (finite projected TTC AND projected TTC < 1.0 s)`

Per seed/method:

`critical-scenario discovery rate = critical scenarios / valid completed simulations`

Missing projected TTC remains missing and contributes no finite TTC critical event.

## Secondary endpoints

- Valid/completed denominator and completion rate
- Collision rate
- Finite projected-TTC count and missing count
- TTC below 1.0-s event rate
- Minimum center-to-center distance
- Mean and median finite TTC
- Mean and finite cut-in-rectangle TTC
- Parameter diversity
- Marginal coverage
- Joint coverage, if the preregistered bins are reported
- Redundancy
- Generation time
- Simulation wall-clock time
- LLM retry/fallback rates
- Candidate feasibility accept/reject counts
- Generation, CARLA, invalid-scenario, and timeout failure rates

## Per-run/per-seed reporting

Every run artifact must retain:

- experiment ID, master seed, run seed, method, outer attempt index
- proposal index and proposal trace
- predicted gap and feasibility reason
- scenario ID and parameters
- LLM retry count and generation time
- feedback payload for Proposed G2V
- selected-candidate record
- spawn-pair ID and pool ID
- completion, validity, collision callbacks, TTC status/reason, and minimum center-to-center distance

Missing metric fields must be represented as `N/A` or missing in summary tables and explained as:

- no finite projected TTC
- outside lateral corridor
- non-closing relative motion
- no collision/pre-collision sample evidence
- or simulation did not complete

## Statistical unit and tests

The unit of inference is the master seed. Aggregate each method within each seed. Do not use scenarios or attempts as independent observations.

Predeclare five paired comparisons: Proposed G2V versus each baseline. The primary metric is critical-scenario discovery rate.

Use:

- paired exact Wilcoxon signed-rank test for n >= 6 usable pairs
- paired percentile bootstrap 95% confidence interval
- paired rank-biserial effect size where ranks are defined
- exact p-values and Holm-adjusted p-values

Apply Holm correction separately across the five baseline comparisons for each primary and secondary metric.

Report both uncorrected and Holm-adjusted p-values. Do not report statistical significance without the corrected result.

## Missing-data policy

Missing TTC remains missing. Missing TTC is not zero. A missing projected TTC does not count as a finite TTC-critical event.

Collision and critical-scenario discovery are reported separately only because they are conceptually distinct, not as independent evidence. If the observed per-run values coincide, describe the overlap and avoid claiming two discoveries.

## Stopping and defect rules

Stop a method at three valid completions or five outer attempts.

Stop the affected complete seed set and preserve partial data for a genuine implementation defect. A correctable defect requires a minimal fix, regression test, frozen V4 snapshot, and rerunning all six methods for all affected seeds under new IDs. Expected timeouts, feasibility rejection, and CARLA runtime failures remain recorded outcomes.

No threshold, candidate weight, bound, verifier, or attempt budget may be changed from observed pilot outcomes.

## Preservation

Preserve:

- calibration IDs 9115–9117
- all historical raw and processed results
- 4201–4208 earlier holdout runs
- seed 9111 and all 9111 files

No earlier run is mixed into V3 final seed means.
