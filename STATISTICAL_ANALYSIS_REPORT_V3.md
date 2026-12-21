# V3 Statistical Analysis Report

**Unit of inference:** master seed

**Primary endpoint:** collision OR finite projected TTC below 1.0 s among valid completed simulations

**Comparisons:** Proposed G2V versus each of five baselines

**CI:** 4000-sample paired percentile bootstrap

**Test:** exact paired two-sided Wilcoxon signed-rank

**Multiplicity:** Holm correction across five baselines separately for the primary metric

## Primary result

See [paired_comparisons_holm.csv](./results/processed/final_v3/paired_comparisons_holm.csv).

Significant primary comparisons after Holm correction:

- Proposed versus Random: +36.11 pp, Holm p=0.001316
- Proposed versus Search-only: +47.22 pp, Holm p=0.003559

No Holm-significant primary result was found for Independent LLM, Scenic-inspired DSL, or ChatScene-inspired.

## Missing data

Missing projected TTC remains missing. 4310 Independent LLM had five attempts and zero valid completions, so its seed primary endpoint is `N/A`.

## Independent units

Individual CARLA scenarios and outer attempts are not independent units. Pairs are equal-weighted by master seed.

## Caution

Native infrastructure interruptions, five-attempt noncompletion, and missing TTC are part of the observed experiment. The complete data is described without hiding failures.
