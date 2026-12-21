# Final V3 Experiment Report

**Seeds:** 4301–4330

**Pool:** Town10HD_Opt / `ebfd6786fd22c391`

**Status:** 30 allocated directories reconciled; 4322 and 4327 exact resume histories preserved

## Completion and failure counts

| Method | Outer attempts | Valid completions | Generation failures | Simulation failures | Interrupted |
|---|---:|---:|---:|---:|---:|
| Random | 97 | 90 | 5 | 0 | 2 |
| Search-only | 93 | 90 | 3 | 0 | 0 |
| Independent LLM | 121 | 87 | 33 | 0 | 1 |
| Scenic-inspired DSL | 117 | 85 | 31 | 0 | 1 |
| ChatScene-inspired | 96 | 89 | 7 | 0 | 0 |
| Proposed G2V | 118 | 85 | 32 | 0 | 1 |

There is no valid result row for 4310 Independent LLM. It is a zero-completion seed outcome, not a missing cell to be filled or imputed.

## Primary endpoint

Primary endpoint:

`collision OR (finite projected TTC AND projected TTC < 1.0 s)`

Seed-level primary rates are in [per_seed_primary_critical_rates.csv](./results/processed/final_v3/per_seed_primary_critical_rates.csv). Paired Proposed-versus-baseline estimates and Holm-adjusted p-values are in [paired_comparisons_holm.csv](./results/processed/final_v3/paired_comparisons_holm.csv).

| Proposed vs baseline | Mean paired difference | 95% bootstrap CI | Exact p | Holm p |
|---|---:|---:|---:|---:|
| Random | +36.11 pp | +22.22 to +50.56 | 0.000263 | 0.001316 |
| Search-only | +47.22 pp | +26.10 to +66.67 | 0.000890 | 0.003559 |
| Independent LLM | -14.37 pp | -28.74 to -1.72 | 0.041136 | 0.123408 |
| Scenic-inspired DSL | -7.22 pp | -20.56 to +5.56 | 0.254530 | 0.270895 |
| ChatScene-inspired | +8.33 pp | -6.11 to +21.67 | 0.135448 | 0.270895 |

The Search-only exact p was 0.000890 and Holm p 0.003559.

## TTC missingness

Missing projected TTC remains missing. No zero imputation was applied. Missingness reasons continue to be reported as raw TTC status/reason evidence.

## Collision overlap

Collision and critical-scenario discovery are reported together because a collision also satisfies the primary OR rule; they are not independent positive evidence. Separate counts are retained in the processed tables.

## Data integrity

- All 30 experiment directories exist.
- Every result run ID is unique within its seed.
- 642 outer attempt details correspond to 642 attempt CSV rows.
- 526 valid completed result rows correspond to the six method totals.
- Interruptions are represented and not converted to completions.
- Native CARLA/Python interruptions occurred in the fixed seed set and were preserved through exact resume.
- No historical or calibration directories were replaced.

## Statistical limitation

The complete results support descriptive and paired inferential summaries, but independent reproducibility, infrastructure interruption, missing TTC, and seed-clustered uncertainty must remain visible. The report makes no unsupported superiority claim.
