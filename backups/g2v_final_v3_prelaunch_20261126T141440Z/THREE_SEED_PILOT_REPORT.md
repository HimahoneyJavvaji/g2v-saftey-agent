# Three-Seed V3 Calibration Pilot Report

**Calibration seeds:** 9115, 9116, 9117

**Experiment IDs:**

- `g2v_joint_feas_calibration_9115_v1`
- `g2v_joint_feas_calibration_9116_v1`
- `g2v_joint_feas_calibration_9117_v1`

**Implementation:** post-selection-correction V3

**Snapshot:** `backups/g2v_post_selection_correction_v3_20261126T131015Z`

**Map and pool:** CARLA 0.9.15; Town10HD_Opt; pool ID `ebfd6786fd22c391`

**Shared policy:** three valid-completion target, five outer attempt indices per method/seed, maximum three candidate proposals per outer attempt, fixed 15-second duration, unchanged individual bounds and safety thresholds, and strict `gap_at_cut_in > 2.0 m`.

No final experiment was started.

## 1. Per-method/per-seed results

| Seed | Method | Outer attempts | Valid completions | Completion fraction | Generation failures | CARLA failures | Critical scenarios | Collisions |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 9115 | Random | 3 | 3 | 100.0% | 0 | 0 | 1 | 1 |
| 9115 | Search-only | 3 | 3 | 100.0% | 0 | 0 | 0 | 0 |
| 9115 | Independent LLM | 5 | 3 | 60.0% | 2 | 0 | 3 | 3 |
| 9115 | Scenic-inspired DSL | 4 | 3 | 75.0% | 1 | 0 | 3 | 3 |
| 9115 | ChatScene-inspired | 3 | 3 | 100.0% | 0 | 0 | 2 | 2 |
| 9115 | Proposed G2V | 3 | 3 | 100.0% | 0 | 0 | 3 | 3 |
| 9116 | Random | 3 | 3 | 100.0% | 0 | 0 | 0 | 0 |
| 9116 | Search-only | 3 | 3 | 100.0% | 0 | 0 | 0 | 0 |
| 9116 | Independent LLM | 3 | 3 | 100.0% | 0 | 0 | 3 | 3 |
| 9116 | Scenic-inspired DSL | 4 | 3 | 75.0% | 1 | 0 | 1 | 1 |
| 9116 | ChatScene-inspired | 3 | 3 | 100.0% | 0 | 0 | 3 | 3 |
| 9116 | Proposed G2V | 3 | 3 | 100.0% | 0 | 0 | 2 | 2 |
| 9117 | Random | 3 | 3 | 100.0% | 0 | 0 | 0 | 0 |
| 9117 | Search-only | 3 | 3 | 100.0% | 0 | 0 | 1 | 1 |
| 9117 | Independent LLM | 3 | 3 | 100.0% | 0 | 0 | 3 | 3 |
| 9117 | Scenic-inspired DSL | 3 | 3 | 100.0% | 0 | 0 | 2 | 2 |
| 9117 | ChatScene-inspired | 3 | 3 | 100.0% | 0 | 0 | 2 | 2 |
| 9117 | Proposed G2V | 3 | 3 | 100.0% | 0 | 0 | 2 | 2 |

## 2. Pooled completion estimate

| Method | Valid completions / outer attempts | Completion fraction | 95% Wilson interval |
|---|---:|---:|---:|
| Random | 9/9 | 100.0% | 70.1–100.0% |
| Search-only | 9/9 | 100.0% | 70.1–100.0% |
| Independent LLM | 9/11 | 81.8% | 52.3–94.9% |
| Scenic-inspired DSL | 9/11 | 81.8% | 52.3–94.9% |
| ChatScene-inspired | 9/9 | 100.0% | 70.1–100.0% |
| Proposed G2V | 9/9 | 100.0% | 70.1–100.0% |

All six methods reached the three-completion target in all three seeds. Independent LLM and Scenic-inspired DSL had lower pooled completion fractions because 9115 and 9116 generated feasibility rejections. No CARLA execution failure occurred in the three-seed calibration set.

The Wilson intervals are descriptive pooling across 27–33 possible method observations. They do not replace master-seed inference.

## 3. Feasibility acceptance/rejection counts

Across attempt-detail proposal traces:

| Seed | Proposal trace rows | Accepted | Rejected |
|---|---:|---:|---:|
| 9115 | 63 | 37 | 26 |
| 9116 | 57 | 39 | 18 |
| 9117 | 54 | 33 | 21 |
| Total | 174 | 109 | 65 |

The strict gate rejected 37.4% of proposal trace rows overall. The acceptance/rejection split is not a completion denominator: proposals can be retried within one outer attempt, and rejected proposals do not create extra CARLA simulations or outer attempt indices.

The pool, route geometry, lane direction, and route checks were not implicated by these proposal rejections. The accepted distributions remain conditioned on the strict joint kinematic relationship.

## 4. Failure breakdown

There were 58 outer attempts and 54 valid completed result rows.

- Generation failures: 4 total
  - Independent LLM: 2
  - Scenic-inspired DSL: 2
- CARLA execution failures: 0
- Rejected joint-kinematic candidates: 65 proposal rows
- Valid CARLA simulations: 54
- Invalid completed result rows: 0

No proposal trace contained more than three candidate rows.

## 5. Critical-scenario discovery and secondary metrics

Equal-weight seed means for the primary critical-scenario discovery rate:

| Method | 9115 | 9116 | 9117 | Equal-weight seed mean |
|---|---:|---:|---:|---:|
| Random | 33.3% | 0.0% | 0.0% | 11.1% |
| Search-only | 0.0% | 0.0% | 33.3% | 11.1% |
| Independent LLM | 100.0% | 100.0% | 100.0% | 100.0% |
| Scenic-inspired DSL | 100.0% | 33.3% | 66.7% | 66.7% |
| ChatScene-inspired | 66.7% | 100.0% | 66.7% | 77.8% |
| Proposed G2V | 100.0% | 66.7% | 66.7% | 77.8% |

Collision rates equal the critical-scenario rates in this calibration set because critical rows were collision-dominated and the three seeds were too small for a meaningful independent critical-TTC-only estimate. Present collision rate and critical-scenario discovery as related, not independent, endpoints.

Finite TTC observations:

- Seed 9115: 14 finite, 4 missing
- Seed 9116: 16 finite, 3 missing
- Seed 9117: 18 finite, 0 missing

Missingness concentrated outside the LLM methods: Random and Search-only had missing TTC values in 9115/9116; Scenic had one missing value in 9116. Independent LLM, ChatScene-inspired, and Proposed G2V had no missing TTC values in the calibration rows.

Additional processed summaries by seed are preserved in:

- `results/raw/g2v_joint_feas_calibration_9115_v1/processed/`
- `results/raw/g2v_joint_feas_calibration_9116_v1/processed/`
- `results/raw/g2v_joint_feas_calibration_9117_v1/processed/`

Generation time remained dominated by Ollama methods. The seed-level processed tables contain median, standard deviation, and 95th percentile generation-time fields.

## 6. G2V feedback and isolation

V3 G2V fallback and normal candidate paths contain a pre-ranking feasibility filter and a generic runner gate immediately before CARLA. Proposed G2V traces preserve prior verification, diagnosis, candidate selection, and fallback records. The five baselines do not receive G2V semantic diagnosis or verification-history feedback.

## 7. Data integrity and raw-to-processed reconciliation

For all three seeds:

- Attempt CSV row counts equal attempt-detail JSON counts.
- Every result row has a unique run ID.
- Every completed attempt status has one result row.
- No completed result is a generation-failure or simulation-failure row.
- Failed-attempt files correspond to generation failures.
- No simulation-failure record exists.
- Every experiment metadata and pool file reports pool ID `ebfd6786fd22c391`.
- All three archived maps are Town10HD_Opt.

Seed 9111 remains preserved at 66 files and was not resumed. The calibration IDs are separate and no holdout result was merged into the calibration report.

## 8. Updated completion-rate estimate and uncertainty

The pooled completion fractions are:

- Random 100%
- Search-only 100%
- Independent LLM 81.8%
- Scenic-inspired DSL 81.8%
- ChatScene-inspired 100%
- Proposed G2V 100%

Only three master seeds are available. These seed-level estimates are highly uncertain and cannot establish G2V superiority. Independent LLM and Scenic-inspired DSL differences require a larger, preregistered set of independent seeds. Missingness and varying task difficulty must remain explicit.

## 9. Practical common attempt-budget recommendation

The measured data supports a common five-attempt budget for a subsequent final pilot or confirmatory experiment:

- Maximum five outer attempts per method/master seed
- Target three valid completions
- Maximum three candidate proposals per outer attempt
- Stop after the target or five attempts

This policy gave all six methods three completions in all three calibration seeds. Independent LLM and Scenic exceeded five? No: no method used a sixth outer attempt. Therefore the data supports retaining five for an adequately planned staged experiment, with no silent completion-budget advantage.

The budget is a protocol recommendation, not proof that 5 will reach 3 in every later seed or an estimate of the required number of master seeds.

## 10. Proposed final multi-seed protocol

### Implementation freeze

Use the V3 snapshot and no source/configuration changes. Freeze:

- Town10HD_Opt and pool `ebfd6786fd22c391`
- Llama 3.1 8B, Ollama request and deadline policy
- Six method definitions
- Strict gap gate and no more than three proposals
- Five-attempt ceiling and three-completion target
- TTC, collision, distance, and missing-data definitions

### Unit of inference

Use master seeds as independent units. Aggregate scenarios within each seed/method. Do not treat repeated attempts or scenarios as independent seeds.

### Primary endpoint

Critical-scenario discovery rate in valid completed simulations.

### Secondary endpoints

Collision rate, finite TTC distribution and missingness, minimum center-to-center distance, parameter diversity/coverage, redundancy, valid-completion rate, failure rate, generation time, and simulation runtime.

### Seed and sample size

Do not claim confirmatory superiority from three calibration seeds. Predefine a larger equal-weight master-seed allocation before launch. Use only holdout seeds 4201–4230 or a newly approved seed group. Estimate a practical final number from seed-level effect and variance estimates and a preregistered power target; if the required size exceeds available time or resources, report the limitation rather than labeling the study confirmatory.

### Statistics

Use paired comparisons against each of the five baselines on equal-weight seed means, report effect sizes and percentile bootstrap confidence intervals, then apply Holm correction per metric. Do not treat missing TTC as zero.

### Stopping and defects

Preserve partial runs. Stop for infrastructure or code defects rather than tuning thresholds. Restart the affected complete seed set under a new experiment ID if the implementation behavior changes.
