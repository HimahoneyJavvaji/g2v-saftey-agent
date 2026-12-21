# Final experiment report — blocked, partial evidence only

## Outcome

**The five-seed, six-method evaluation did not complete.** The protocol planned 90 valid CARLA-completed simulations: three per method for each of seeds 9501–9505. The preserved fresh evidence contains **51/90** valid completed simulations.

| Method | 9501 | 9502 | 9503 | 9504 | 9505 | Total |
|---|---:|---:|---:|---:|---:|---:|
| Random | 3/3 | 3/3 | 3/3 | 0/3 not run | 0/3 not run | 9/15 |
| Search-only | 3/3 | 3/3 | 3/3 | 0/3 not run | 0/3 not run | 9/15 |
| Independent LLM | 3/3 | 3/3 | 3/3 | 0/3 not run | 0/3 not run | 9/15 |
| Scenic-inspired DSL | 3/3 | 3/3 | 3/3 | 0/3 not run | 0/3 not run | 9/15 |
| ChatScene-inspired | 3/3 | 3/3 | 3/3 | 0/3 not run | 0/3 not run | 9/15 |
| Proposed G2V-V4.1 | 3/3 | 3/3 | 0/3 interrupted | 0/3 not run | 0/3 not run | 6/15 |

Five baselines produced 45/45 planned completions for the three executed seeds. G2V-V4.1 produced six valid completed simulations in seeds 9501–9502; two runs per seed had incomplete maneuvers and are not described as completed safe cut-ins. Seed 9503 had one started G2V attempt, no attempt result, and no valid completion. Seeds 9504–9505 were not started. The shortfall is **39**: three G2V completions for seed 9503, plus all 18 completions in each of seeds 9504 and 9505.

FGBM was not included. Exactly the six registered methods are present in the comparison tables. The earlier interrupted experiment IDs and frozen historical evidence were not merged into this fresh evaluation.

## Attempts and reliability

| Method | Started attempts | Valid completions | Generation failures | Unresolved/interrupted |
|---|---:|---:|---:|---:|
| Random | 9 | 9 | 0 | 0 |
| Search-only | 9 | 9 | 0 | 0 |
| Independent LLM | 11 | 9 | 2 | 0 |
| Scenic-inspired DSL | 10 | 9 | 1 | 0 |
| ChatScene-inspired | 11 | 9 | 2 | 0 |
| Proposed G2V-V4.1 | 7 | 6 | 0 | 1 |

The G2V fresh traces contain 33 model requests, 18 rejected responses, 12 retry requests, and 17 strict feasibility rejections; one additional rejected response was a configuration mismatch. These are proposal/request counts, not simulator runs. The G2V 9503 attempt generated a feasible candidate before CARLA streaming failed. Rejected proposals and unsuccessful generation attempts were not counted as completions.

## Descriptive safety evidence

The following are observed pooled outcomes, **not a fair final ranking**: baseline methods have nine valid completions across three seeds, while G2V has six across two seeds.

| Method | Collision count / valid runs | Critical discovery count / valid runs | Finite minimum-TTC observations |
|---|---:|---:|---:|
| Random | 6/9 (66.7%) | 6/9 (66.7%) | 7 |
| Search-only | 3/9 (33.3%) | 3/9 (33.3%) | 6 |
| Independent LLM | 7/9 (77.8%) | 7/9 (77.8%) | 8 |
| Scenic-inspired DSL | 7/9 (77.8%) | 7/9 (77.8%) | 9 |
| ChatScene-inspired | 7/9 (77.8%) | 7/9 (77.8%) | 9 |
| Proposed G2V-V4.1 | 3/6 (50.0%) | 3/6 (50.0%) | 4 |

Critical discovery is collision or finite minimum TTC below 1.0 s. The finite TTC counts differ from the valid-run denominators; null TTC values were not replaced with zero. These incomplete pooled observations do not support a superiority claim.

## Paired seed comparisons

Only seeds 9501 and 9502 contain valid results for all six methods, giving **two paired seed observations**, not the five planned. The accompanying statistical CSV reports exact exploratory paired Wilcoxon results and Holm-adjusted values for those two seeds; 95% confidence intervals are marked N/A because the protocol is incomplete and the independent-seed sample is too small. There is no statistically significant G2V superiority claim. No result should be promoted as the final six-method comparison.

For the collision-rate metric, the equal-weight paired difference (G2V minus baseline) was 0.0 percentage points versus Random, +50.0 points versus Search-only, −33.3 points versus Independent LLM, −16.7 points versus Scenic-inspired DSL, and −16.7 points versus ChatScene-inspired. Exact two-sided p-values were 1.0, 0.5, 1.0, 1.0, and 1.0 respectively; Holm-adjusted values were 1.0 for all five. With only two seeds these are exploratory and severely underpowered.

## Runtime root cause

The original V4.1 prompt-contamination defect and its verified correction are documented in `RUNTIME_ROOT_CAUSE_AND_FIX.md` and the root-level `G2V_V4_1_RUNTIME_ROOT_CAUSE_REPORT.md`. During fresh seed 9503, the generation trace shows five infeasible proposals rejected and one feasible proposal accepted. CARLA logs then show repeated streaming-client connection refusals and a 60-second actor-destruction timeout. The exact lower-level CARLA trigger is unresolved; there is no corresponding attempt-result row or server-side log. Execution stopped rather than risk continuing with unreliable simulator evidence.

## Validation and integrity

- Offline test suite after the V4.1 code repair: **262 passed in 8.16 s**; focused V4.1 suite: **51 passed**. Python 3.7.9 compilation passed.
- Current live checks: CARLA Python API/server 0.9.15, Town10HD_Opt, 155 spawn points; Ollama API reachable with `llama3.1:8b` present. These post-failure checks do not establish streaming health during the failed attempt.
- No historical raw data was edited. Fresh seeds 9501–9503 raw results, attempts, generation traces, configs and logs are preserved. No cleanup moves or deletions were made.
- The tables and checkpoint plots are reproducible using `generate_partial_evidence.py`; the plots are explicitly marked partial, not publication-ready final comparisons.

## Final status

**BLOCKED; 51/90 completed.** Final five-seed statistics, full paper-ready comparison, and drafting claims are withheld. No replacement results were fabricated. See `FINAL_INTEGRITY_AUDIT.md`, `METRIC_DEFINITIONS_AND_FORMULAS.md`, and `PAPER_DRAFTING_HANDOFF.md`.
