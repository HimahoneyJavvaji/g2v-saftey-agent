# Paper-drafting handoff

## Authoritative result

The final six-method comparison is complete: **90/90 valid CARLA simulations**, five common seeds (9501–9505), 3/3 completions in each method–seed cell, and 90 unique valid scenario IDs. The methods are Random, Search-only, Independent LLM, Scenic-inspired DSL, ChatScene-inspired, and proposed G2V-V4.1.

Pooled collisions were Random 8/15 (53.3%), Search-only 6/15 (40.0%), Independent LLM 13/15 (86.7%), Scenic DSL 12/15 (80.0%), ChatScene 12/15 (80.0%), and G2V 9/15 (60.0%). Critical discovery rates were respectively 9/15, 6/15, 13/15, 12/15, 12/15, and 9/15. G2V produced the largest observed mean normalized parameter diversity (0.3752) and marginal range coverage (56.29%), but this is descriptive only.

The common parameter-derived feasibility audit found 0/15 executed-scenario violations for each method under the strict predicted-gap > 2.0 m rule. This is separate from candidate-generation rejections; equivalent baseline candidate-rejection traces are unavailable.

The 315-row, 63-metric paired analysis includes not-estimable flags where comparable values are absent. Five-seed paired tests with the frozen per-metric Holm correction found **no statistically significant comparison** at 0.05 (smallest adjusted p = 0.3125). Do not claim G2V is superior or best on every metric. It is defensible to describe G2V as a closed-loop generation-to-verification method and report its observed outcome, feasibility/rejection trace, and diversity values alongside all methods and limitations.

## Important qualifications

- Seven of 15 valid G2V simulations had incomplete maneuvers; they are not completed safe cut-ins.
- G2V minimum TTC was finite in 10/15 runs; 5 are N/A, not zero. Finite observations averaged 2.501 s; 3/10 were below 1 s and 7/10 below 2 s.
- G2V had 75 LLM requests/responses, zero request failures, 27 retry requests, 39 rejected responses (38 feasibility, one scenario-configuration), and one interrupted outer attempt. Generation duration is unavailable in the preserved trace schema.
- Baseline candidate-level feasibility rejection counts are unavailable for comparable counting. Classification metrics are not calculated because shared independent ground truth is absent.
- Five seeds provide low statistical power. The CARLA client cleanup mitigation was validated, but the original Unreal crash trigger remains unknown.

## Authoritative files

- Main results and method-by-method findings: [FINAL_EXPERIMENT_REPORT.md](./FINAL_EXPERIMENT_REPORT.md)
- Protocol: [FINAL_EXPERIMENT_PROTOCOL.md](./FINAL_EXPERIMENT_PROTOCOL.md) and [FINAL_FIVE_SEED_PRELAUNCH_PROTOCOL.md](./FINAL_FIVE_SEED_PRELAUNCH_PROTOCOL.md)
- Per-seed and pooled data: [SEED_LEVEL_RESULTS.csv](./SEED_LEVEL_RESULTS.csv), [METHOD_COMPARISON.csv](./METHOD_COMPARISON.csv), [SAFETY_METRICS.csv](./SAFETY_METRICS.csv), [GENERATION_RELIABILITY.csv](./GENERATION_RELIABILITY.csv), [DIVERSITY_METRICS.csv](./DIVERSITY_METRICS.csv)
- Paired inference: [STATISTICAL_COMPARISON.csv](./STATISTICAL_COMPARISON.csv)
- Definitions: [FINAL_METRIC_DEFINITIONS.md](./FINAL_METRIC_DEFINITIONS.md)
- Attempts and rejected proposals: [FAILURE_AND_RETRY_LOG.csv](./FAILURE_AND_RETRY_LOG.csv)
- Raw evidence: [raw_final_baselines/](./raw_final_baselines/) and [raw_final_g2v_v4_1/](./raw_final_g2v_v4_1/)
- Figures: `FINAL_COLLISION_RATES_BY_SEED.png`, `FINAL_COMPLETION_COUNTS_BY_SEED.png`, `FINAL_PARAMETER_DIVERSITY_AND_COVERAGE.png`
- Runtime incident and mitigation: [CARLA_RUNTIME_DIAGNOSIS_AND_VALIDATION.md](./CARLA_RUNTIME_DIAGNOSIS_AND_VALIDATION.md)
- Integrity: [FINAL_INTEGRITY_AUDIT.md](./FINAL_INTEGRITY_AUDIT.md), [SHA256SUMS.txt](./SHA256SUMS.txt)
- Reproduction: [generate_final_evidence.py](./generate_final_evidence.py)
