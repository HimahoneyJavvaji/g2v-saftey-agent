# G2V-V4 Baseline Diagnosis

## Scope and preservation

This diagnosis is based on the V3 implementation, final V3 attempt/result records, existing V3 reports, and the separate failed 9101-9103 engineering pilot report. It is not a claim that V4 improves safety performance. No algorithm, configuration, or FINAL V3 record was changed for this diagnosis. A SHA-256 baseline for 2,213 existing V3 evidence files is stored at [`integrity/final_v3_integrity_before.json`](./integrity/final_v3_integrity_before.json).

The final V3 experiment remains frozen. New implementation and pilot artifacts belong under `results/g2v_v4_development/`, `src/g2v_v4/`, and a separate V4 configuration path. The five baselines and the existing V3 Proposed implementation are not to be edited in place.

## Existing V3 flow

1. A method produces up to three candidate proposals per outer attempt. The LLM generator parses JSON, constructs a `CutInScenario`, and checks schema and configured scalar bounds. Generation traces are persisted.
2. The runner evaluates each candidate with the shared joint cut-in feasibility rule, `gap_at_cut_in > 2.0 m`, and rejects infeasible candidates before CARLA.
3. Random, Search-only, Independent LLM, Scenic-inspired DSL, and ChatScene-inspired select the first feasible proposal. These methods do not receive G2V semantic diagnosis; Search-only receives numeric verification in its own algorithm.
4. Proposed G2V sends the previous scenario, verification result, deterministic diagnosis, mutation guidance, and recent archive to the LLM after a valid completed run. On the first attempt it has no verifier feedback.
5. G2V ranks feasible LLM proposals using novelty, underrepresented-region score, guidance adherence, a safety-relevance score based on the previous verification, and a validity indicator. If no eligible LLM proposal exists, it tries bounded fallback candidates. Selection and candidate traces are persisted.
6. The runner applies a final shared feasibility check immediately before simulation, runs CARLA, calls the common verifier, saves the result, and updates G2V state only after valid completed outcomes.
7. Scenario memory stores attempted scenarios as well as result evidence. Numeric diversity uses normalized L1 distance over ego speed, NPC speed, initial gap, and cut-in time; the similarity threshold for duplicate detection is 0.005. Fixed simulation duration and descriptive metadata are not diversity dimensions.

## Findings supported by source and records

### Feedback is connected, but outcome-to-action remains coarse

- `src/feedback/diagnosis.py` converts verifier output into a `SafetyDiagnosis` with one recommended field/direction and a textual measurement summary. The categories include `INVALID`, `CRITICAL`, `NEAR_CRITICAL`, `NON_CRITICAL`, and `UNKNOWN`.
- `src/experiments/runner.py` places the previous valid result and diagnosis into `feedback_used`, then passes them to `LLMGenerator.generate_candidates`; `src/llm/prompts.py` serializes that data into the next prompt. Existing `tests/test_proposed_feedback_trace.py` verifies this plumbing using a mock generator.
- In the actual final V3 attempt details, 77 attempts contain verifier feedback. Among 56 selected scenarios with a linked previous scenario, the selected four-variable numeric parameter vector differs from the previous vector. This supports that the loop is exercised and candidates change; it does not demonstrate that the LLM understood the feedback or that changes improved outcomes.
- The feedback is predominantly one-step textual guidance. There is no fitted outcome model or statistical learning of parameter effects. Archive novelty and occupancy are computed, but historic verifier results are not used to estimate a candidate's probability of criticality. The current safety-relevance term scores the previous result and whether the candidate moves as directed; it is not an empirically validated prediction of the candidate's next result.
- Diagnosis uses minimum TTC and minimum distance rules, plus collision and closing speed, to choose a single mutation direction. It does not expose a typed outcome state describing safe-to-critical search, measured critical boundary, collision outcome, invalid execution, and feasibility rejection as separate structured cases to the LLM.

### Candidate choice and diversity

- Feasibility and schema/config validity are gates, not soft objectives. Candidate scoring in `src/scenario/feedback_generator.py` uses configured weights; in the inspected configuration they are novelty 0.45, underrepresented region 0.25, guidance 0.20, safety relevance 0.10, and validity 0.05. These weights sum to 1.05, and validity is normally 1 for already eligible candidates, so it has little or no ranking effect.
- No separate candidate critical-scenario potential estimate or candidate-specific generation reliability measure is included in the score.
- The fallback candidate generator uses a finite list of fixed step multipliers, deterministic secondary-coordinate changes, and a seeded index. It checks bounds and feasibility. It may fail to supply candidates when the chosen guidance direction has no feasible variation.
- The batch selector first tries novel, guidance-compliant candidates, then fallback candidates. If none are eligible, it can select a valid candidate even when it is duplicate or does not follow guidance. That is explicit recovery behavior, but weakens the guarantee that novelty/guidance preferences are met.
- In the final V3 G2V outcomes, `duplicate_flag` is false for all 85 valid result rows, and no exact parameter-vector duplicates occur within any one seed's G2V batch. This supports no observed within-batch repeated effective configurations under those calculations, not a general guarantee against repeats. Exact vectors recur across separate seeds, which are independent batches and not counted as within-batch redundancy.

### Feasibility and fallback

- V3 has a shared cross-method feasibility gate, filters generated candidates, checks G2V fallback candidates, and rechecks the selected scenario before CARLA. Existing tests cover the strict 2 m boundary and multiple selection paths.
- `select_feedback_candidate` validates the direct candidate, mutation, bounded fallback, and final retained candidate through shared feasibility/config checks. `select_feedback_candidate_batch` also filters LLM and fallback candidates before scoring.
- No evidence in the inspected V3 paths or attempt records shows a V3 candidate reaching CARLA without the strict feasibility check. V4 will preserve the rule and add isolated path-level tests rather than relaxing it.

### Generation failures and external pilot blocker

The 118 final V3 Proposed attempts reconcile as 85 completed, 32 generation failures, and 1 process interruption. The 32 generation failures divide into:

| Recorded category | Count | Recorded explanation |
|---|---:|---|
| Joint kinematic feasibility failure | 23 | No Proposed G2V candidate passed the shared feasibility rule |
| Generation timeout | 9 | Candidate generation exceeded the 60-second deadline |

These are not interchangeable causes. The 23 attempts had candidates that were rejected by the joint rule; they are not evidence of malformed JSON. The nine timeouts are not evidence of infeasible scenarios. Attempt records do not establish that parser defects caused either category.

The separate 9101-9103 pilot report describes a different, later shared blocker: zero valid spawn pairs were produced on Town10HD_Opt, so all 90 attempts failed before actor spawning and none exercised verifier feedback. This supports treating spawn-pool availability as a pilot preflight gate; it does not explain the final V3 generation failures.

## Weaknesses to address in V4

1. Feedback is persisted and propagated, but it is mainly prose plus one field/direction. Distinct outcomes do not have a typed representation or explicit adaptation policy.
2. Selection uses heuristic novelty, coverage, guidance, and previous-run relevance. It neither predicts critical-scenario potential from archived outcomes nor includes a meaningful candidate-specific reliability measure; its inspected weights are not normalized.
3. The current fallback may return a valid but duplicate or non-guidance-compliant candidate if every preferred option is unavailable. This is safe from a feasibility bypass but does not guarantee its exploration/exploitation intent.
4. The final V3 attempt evidence shows 23 no-feasible-candidate generation failures and 9 timeouts. Any reliability work should retain these distinct failure classes, bounded budgets, and full traces instead of disguising them as successes.
5. LLM output is already strict JSON plus schema/bounds validation. No evidence currently supports replacing the parser or treating malformed output as the primary V3 problem. V4 should improve actionable retry prompts and diagnostics only if tests and recorded traces demonstrate need.
6. Similarity and memory are parameter-based, not scenario-ID-based, which is appropriate. The current duplicate metric demonstrates no within-seed repeated results, but does not establish a formal cross-batch diversity guarantee.

## Proposed V4 modifications

Implementation will be isolated from `src/scenario/feedback_generator.py`, `src/feedback/diagnosis.py`, and the six-method runner so existing methods and frozen records remain unchanged.

1. Define a typed, serializable verification-feedback record: collision, finite TTC or explicit status/reason, measured distance, closing speed, verification validity/outcome, failure reason, and the exact scenario parameters. Never coerce unavailable measurements to zero.
2. Map feedback to explicit bounded adaptation states using existing frozen thresholds and the feasibility rule. Distinguish no/invalid measurement, non-critical/safe interaction, near-critical evidence, finite critical TTC, and observed collision. A collision is not treated as an instruction to make every subsequent scenario more aggressive; invalidity is not treated as safety evidence. Do not invent a new TTC cutoff or tune from final V3.
3. Keep feasibility, schema, bounds, and accepted-value checks as hard gates after initial generation, every mutation, every fallback, selection, and immediately before CARLA. Persist rejected candidate values and reasons.
4. Add an auditable deterministic multi-objective rank for eligible candidates, with normalized component definitions and weights fixed in the V4 config before any pilot data is observed. Feasibility remains a hard gate. Historical criticality potential will only be estimated from stored outcomes with an explicit method and a neutral/unknown state when evidence is insufficient. Candidate-specific generation-reliability evidence must come from recorded parsing/validation/retry trace, not from assumptions about a candidate.
5. Use canonical fingerprints over effective variable parameters and normalized L1 distance. Keep novelty and underrepresented-region signals separate; do not report increased diversity unless measured. Record all duplicates; if no novel candidate exists, expose that fallback status rather than silently presenting it as novel.
6. Keep bounded LLM retries, classify timeout, transport, JSON parse, schema/bounds, duplicate, and joint-feasibility rejection separately, and include each rejected response/candidate trace. Recovery must remain a failed attempt when no valid candidate is produced.
7. Add deterministic unit/integration tests for feedback propagation and outcome differences, retry and failure accounting, repeat detection, each feasibility boundary/path, and reproducibility. Use mocked clients only in tests, not in the actual pilot.

The exact V4 scoring weights and policy thresholds will be specified in the separate V4 configuration and implementation report before the real pilot. They will not be tuned against final V3 results. No implementation or pilot execution is authorized by this diagnosis stage alone.

## Risks and trade-offs

- Structured feedback and additional gates improve auditability but may increase prompt length, timeout frequency, or zero-candidate attempts.
- Conditioning on feasibility changes the generated joint parameter distribution. All future six-method comparisons must apply the same feasibility criterion and comparable candidate budget.
- Novelty pressure can reduce repeated exploration of known critical regions; exploitation of critical examples can reduce broad coverage. Both components and their weights must be frozen before pilot evaluation.
- Outcome-derived candidate potential can be poorly calibrated with a small archive. V4 must expose evidence count/uncertainty and use a neutral score when training evidence is absent.
- More resampling can increase generator latency. Failed attempts, retries, and rejected candidates must remain part of reliability results.
- A single-method engineering pilot is useful for execution, feasibility, and trace validation, but cannot establish superiority over the six-method V3 holdout.

## Phase 1 conclusion

V3 already has meaningful feedback plumbing, deterministic diagnosis, bounded mutation/fallback, duplicate detection, and strict shared feasibility enforcement. The evidence supports improving the structure and auditability of feedback, the candidate-selection objective, and distinct failure handling. It does not support claiming that V3 feedback failed to propagate, that malformed LLM JSON caused the 32 final V3 G2V generation failures, or that G2V achieved superior critical-scenario discovery. Proceed to isolated V4 implementation only after this diagnosis has been recorded.
