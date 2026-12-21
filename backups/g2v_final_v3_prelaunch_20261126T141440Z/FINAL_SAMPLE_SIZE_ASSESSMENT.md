# Final Sample-Size and Power Assessment

**Assessment date:** 2026-11-26

## Evidence base

The V3 calibration supplied three independent master seeds: 9115, 9116, and 9117.

Primary critical-scenario seed means:

| Method | 9115 | 9116 | 9117 | Seed mean |
|---|---:|---:|---:|---:|
| Random | 33.3% | 0.0% | 0.0% | 11.1% |
| Search-only | 0.0% | 0.0% | 33.3% | 11.1% |

The report values must be treated as the exact calibration table. From the calibration:

- Random: 33.3%, 0.0%, 0.0%
- Search-only: 0.0%, 0.0%, 33.3%
- Independent LLM: 100.0%, 100.0%, 100.0%
- Scenic: 100.0%, 33.3%, 66.7%
- ChatScene: 66.7%, 100.0%, 66.7%
- Proposed: 100.0%, 66.7%, 66.7%

## Three-seed limitation

With three paired seed differences, a signed-rank test has at most a few possible rank patterns and cannot support a reliable confirmatory power calculation. Three seed means also produce one observation for each direction/dispersion pattern and cannot estimate between-seed variance with useful precision.

Therefore:

- no fixed treatment effect should be derived from the three seed means;
- no normal approximation power curve is reliable;
- no exact required n can be honestly reported;
- 30 seeds must not be described as statistically sufficient;
- 30 seeds is a conservative practical target, not a proved-power target.

## Calibration-derived differences

Paired Proposed minus baseline critical-rate differences:

| Baseline | 9115 | 9116 | 9117 | Mean difference |
|---|---:|---:|---:|---:|
| Random | +66.7 pp | +66.7 pp | +66.7 pp | +66.7 pp |
| Search-only | +100.0 pp | +66.7 pp | +33.3 pp | +66.7 pp |
| Independent LLM | 0.0 pp | -33.3 pp | -33.3 pp | -22.2 pp |
| Scenic-inspired DSL | 0.0 pp | +33.3 pp | 0.0 pp | +11.1 pp |
| ChatScene-inspired | +33.3 pp | -33.3 pp | 0.0 pp | 0.0 pp |

These differences reflect the specific three calibration seeds and should not be used as a validated effect size.

## Practical 30-seed recommendation

A 30-seed final allocation is a reasonable practical upper-staged target for the following reasons:

- it provides substantially more independent master-seed evidence than 3;
- it supports paired summary, bootstrap, and Holm reporting;
- it remains within the project’s configured 4201–4230 holdout range, but that range was already used and must not be reused under V3;
- 30 genuinely fresh master seeds are needed outside 4201–4330 as directed by the allocation;
- runtime and Ollama budgets are bounded, but the resource cost remains material.

No claim is made that 30 guarantees 80% power. A post-design seed-level variance assessment after an initial block may be used to choose whether to extend, stop as exploratory, or report the experiment as underpowered. Such adaptation must be preregistered.

## Conservative execution target

Use 30 fresh V3 seeds as a practical staged experiment. Freeze the allocation before launch. Do not change it after seeing individual seed outcomes.

The primary endpoint is the equal-weight Proposed-versus-baseline paired seed critical-discovery rate. Completion and TTC missingness are separate outcomes.

## Power-reporting rule

After the complete final allocation:

- report observed paired mean differences;
- report bootstrap confidence intervals;
- report exact p-values and Holm-adjusted p-values;
- report rank-biserial effect size;
- report observed between-seed standard deviation and interval;
- explicitly state whether 30 pairs provide at least a 30-seed paired confirmatory analysis.

If the final result is infeasible to power to a target effect from the realized variance, classify it as exploratory or inconclusive rather than claim confirmation.
