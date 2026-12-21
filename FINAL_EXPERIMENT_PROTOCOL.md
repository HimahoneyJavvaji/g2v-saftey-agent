# Final Joint-Feasibility Experiment Protocol

**Protocol date:** 2026-11-26

**Protocol status:** pre-registered from the V3 three-seed calibration evidence

**Implementation snapshot:** `backups/g2v_post_selection_correction_v3_20261126T131015Z`

**Snapshot manifest SHA-256:** `A61C428B55CAC3223336A36010192B5CCDEAAC2329BE43FB1C0DED1097E46284`

**Pilot evidence:** [THREE_SEED_PILOT_REPORT.md](./THREE_SEED_PILOT_REPORT.md)

## Objective

Evaluate the six-method cut-in scenario-generation comparison under one frozen implementation, configuration, map, spawn-pool, scenario budget, safety verifier, and master-seed set.

## Frozen implementation

- CARLA: 0.9.15
- Map: Town10HD_Opt
- Spawn-pool ID: ebfd6786fd22c391
- Fixed delta: 0.05 s
- Ego blueprint: vehicle.tesla.model3
- NPC blueprint: vehicle.audi.tt
- Traffic: low
- Weather: clear
- Ego lane: 1
- NPC lane: 2
- Duration: 15 s
- Ego speed: 20–60 km/h
- NPC speed: 15–60 km/h
- Initial gap: 5–40 m
- Cut-in time: 2–8 s
- Strict feasibility: `initial_distance_m + ((npc_speed_kmh - ego_speed_kmh) / 3.6) * cut_in_time_s > 2.0`
- Maximum candidate proposals per outer attempt: 3
- Maximum outer attempts per method/master seed: 5
- Valid-completion target: 3

Key implementation hashes:

- `config/pilot_g2v_spawn_pool_v2.yaml`: `4960d3b9248baebdd94eb6d418f4f56b83fdfafcdfc8ce895d305417d99bc808`
- `src/scenario/feasibility.py`: `f5a214f1ef9cf5babef37cbb88305b7181989d17bbcd80a531a17f3bfaf238ee`
- `src/scenario/feedback_generator.py`: `b02f1f40a2a13c81222770ff838c67c3059cf772f7739000807bc767dc8c3d27`
- `src/experiments/runner.py`: `b577834e81f4df0784ca2fb98e9155c37d6ca45cca0d2f6f4e89a1aad1c0ef4d`

## Active methods

1. Random
2. Search-only
3. Independent LLM
4. LLM + Scenic-inspired DSL
5. ChatScene-inspired
6. Proposed G2V

FGBM is excluded.

## Master-seed allocation

The final experiment uses the configured holdout allocation: master seeds 4201–4230, with one unique experiment ID per seed. Each seed has role `holdout` and uses no historical pilot ID.

Each seed will be run with `--method all --runs 5 --target-completed 3`.

The old 9112–9114 V2 pilot IDs are excluded from final statistical calculations. Seed 9111 and all historical experiments remain excluded.

The V3 calibration IDs `g2v_joint_feas_calibration_9115_v1`, `g2v_joint_feas_calibration_9116_v1`, and `g2v_joint_feas_calibration_9117_v1` are reported separately and excluded from holdout/confirmatory inference.

## Primary and secondary endpoints

The primary endpoint is critical-scenario discovery rate in valid completed simulations: collision or finite projected TTC below 1.0 s.

Secondary endpoints:

- Collision rate
- Finite TTC critical-event rate
- Minimum center-to-center distance
- TTC finite count/missingness
- Parameter diversity and coverage
- Redundancy
- Valid completion rate
- Generation time
- Simulation wall-clock time
- Failure and infeasible-candidate rates

Collision rate and critical-scenario discovery are not independent endpoints if their per-run results are identical under the current safety labels.

## Statistical unit and tests

The independent unit is master seed. Scenario rows are aggregated into one equal-weight seed-method value. Missing TTC remains missing.

Predefined comparisons are Proposed G2V versus each of the five baselines for the primary and each secondary metric. Use paired exact Wilcoxon signed-rank tests where at least 6 paired seeds are usable; otherwise report exact paired bootstrap results and no confirmatory p-value claim. Apply Holm correction across five baseline comparisons for each metric.

Report:

- Equal-weight seed means
- Paired mean differences
- 95% percentile bootstrap intervals
- Exact p-values and Holm-adjusted p-values
- Paired rank-biserial effect size where ranks are defined
- Completion, failure, and missing-metric counts

No result will be excluded for the purpose of improving G2V.

## Completion and stopping

For each method/master seed:

- Run indices 0–4 only.
- Stop after three valid completed simulations or five outer attempts, whichever occurs first.
- Candidate proposals do not create outer attempt indices.
- Generation, feasibility, and CARLA failures remain attempt records.
- A failed attempt is not a completed or valid simulation.

## Missing-data and validity

- Missing TTC remains unknown; never converted to zero.
- Missing distance remains missing.
- Collision callback records must agree with the collision flag.
- All actual result rows must correspond to a distinct run ID and per-run artifact.
- Conflicting or duplicate run rows are reported as defects, not silently excluded.

## Infrastructure and feedback rules

Only Proposed G2V receives prior verification, diagnosis, and G2V candidate-selection semantic feedback. Search-only receives restricted numeric feedback only. Random, Independent LLM, Scenic-inspired DSL, and ChatScene-inspired receive no G2V semantic feedback.

Resume is allowed only for the exact experiment ID, master seed, config, and spawn-pool fingerprint. Any pool mismatch is rejected before actor spawning.

## Defect rule

A genuine implementation defect preserves the partial run, receives a minimal fix and regression test, is documented with source/hash evidence, and requires rerunning the affected complete seed set across all six methods under a new experiment ID. An expected generation timeout, feasibility rejection, or CARLA execution failure is not corrected by changing thresholds or bounds.

## Data preservation

V1 pilot data and 9111 remain historical and unchanged. The 30-seed holdout will have unique new IDs. No pilot result will be merged into the final holdout analysis.
