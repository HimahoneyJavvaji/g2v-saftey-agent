# Final V4.1 Six-Method Evaluation Protocol

## Status and freeze

This protocol is frozen before the repaired evaluation starts. The earlier interrupted experiment at seed 9501 remains separate evidence and is not resumed or combined.

## Methods

Exactly six methods:

1. `random`
2. `search_only`
3. `llm_only`
4. `scenic_dsl`
5. `chatscene`
6. `proposed` implemented only by the isolated G2V-V4.1 runner

FGBM is not included.

## Seeds and budget

Seeds, in execution order: **9501, 9502, 9503, 9504, 9505**.

- Target: 3 valid completed CARLA simulations per method and seed.
- Attempt ceiling: 12 attempts per method and seed.
- Planned target: 18 valid runs per seed, 15 per method, 90 total.
- Stop a method/seed only when its three valid completions are recorded or 12 attempts have been recorded.
- Rejections, generation failures, invalid runs, incomplete maneuvers, simulator failures, and interruptions are retained and are not valid-completion substitutes.
- Run seed 9501 first. Inspect all six method/seed outcomes and integrity before launching seed 9502.
- Every seed receives fresh IDs and output directories. No prior partial experiment is resumed or merged.

| Seed | Baseline experiment ID | G2V-V4.1 experiment ID |
|---:|---|---|
| 9501 | final_v41_repair_seed_9501 | g2v_v4_1_repair_seed_9501 |
| 9502 | final_v41_repair_seed_9502 | g2v_v4_1_repair_seed_9502 |
| 9503 | final_v41_repair_seed_9503 | g2v_v4_1_repair_seed_9503 |
| 9504 | final_v41_repair_seed_9504 | g2v_v4_1_repair_seed_9504 |
| 9505 | final_v41_repair_seed_9505 | g2v_v4_1_repair_seed_9505 |

## Shared CARLA/verifier protocol

- CARLA server and Python API: 0.9.15.
- Map: Town10HD_Opt.
- Fixed delta: 0.05 s.
- Ego: `vehicle.tesla.model3`.
- NPC: `vehicle.audi.tt`.
- Clear weather; traffic density is the fixed `low` metadata label and no background traffic is spawned.
- Ego lane 1; NPC lane 2.
- Simulation duration 15 s.
- Ego speed 20–60 km/h; NPC speed 15–60 km/h.
- Initial distance 5–40 m; cut-in time 2–8 s.
- All methods use the same CARLA simulator/controller, safety verifier, feasibility check and measurement definitions.
- Critical TTC 1.0 s; near-critical TTC 2.0 s; center-distance threshold 8.0 m; lateral TTC corridor 2.5 m.
- Feasibility is strict: `initial_distance_m + ((npc_speed_kmh - ego_speed_kmh) / 3.6) * cut_in_time_s > 2.0 m`.

The exact baseline review YAML and V4.1 YAML are copied without changes into `configurations/`. Per-run configuration snapshots and hashes are also retained with raw results. The only post-development V4.1 behavior change is prompt context projection and additional durable request/interruption tracing; thresholds, weights, validation, selection and simulation settings remain frozen.

## Completion and safety definitions

- A valid completion is a verifier-valid, CARLA-completed simulation. Maneuver completion is a separate field and is never inferred from simulation completion. An incomplete maneuver is not described as safe.
- Critical discovery: collision or finite minimum TTC below 1.0 s among valid completed simulations.
- Collision and safety violations are outcomes, not generator-quality labels.
- Missing TTC, distance, cut-in TTC or closing speed remain null and are not imputed.
- Bounding-box clearance is a projection-gap measurement, not Euclidean physical clearance.
- Feasibility violations are counted from rejected candidates/attempts and are not simulated completions.

## Statistics

The independent unit is master seed. Aggregate each method to one observation per seed before paired inference. Report pooled scenario rates and equal-weight seed-level estimates separately. For proposed-vs-five-baseline comparisons, use paired two-sided Wilcoxon signed-rank tests, paired rank-biserial effect sizes, seed-level bootstrap confidence intervals where defensible, and Holm correction within each metric. Five seeds are exploratory and low-powered; do not claim superiority without supported corrected results. No classification metrics are calculated without a shared valid ground-truth labeling task.

## Stop conditions

Stop the sequence on a systemic prompt/trace persistence defect, method or environment mismatch, CARLA/Ollama unavailability, result overwrite, invalid verifier behavior, integrity mismatch or unexplained target count. Report any shortfall without fabricating replacements.
