# TTC Missingness Investigation

**Snapshot:** V3 calibration

**Seeds:** 9115, 9116, 9117

## Finding

Projected TTC is legitimately missing for 7 of 54 valid calibration result rows:

- 9115: 4 missing
- 9116: 3 missing
- 9117: 0 missing

No missing TTC value was imputed with zero.

## Raw evidence

Every missing result row has complete simulation samples. The raw sample status/reason pairs explain missingness:

| Seed | Method | Run/iteration | Collision | Raw status/reason |
|---|---|---|---|---|
| 9115 | Random | random-0 | False | `non_closing` / `longitudinal_closing_speed_not_above_0.1_mps` |
| 9115 | Search-only | search_only-0 | False | `non_closing` and `outside_lateral_corridor` |
| 9115 | Search-only | search_only-1 | False | `non_closing` and `outside_lateral_corridor` |
| 9115 | Search-only | search_only-2 | False | `non_closing` and `outside_lateral_corridor` |
| 9116 | Random | random-1 | False | `outside_lateral_corridor` / `center_lateral_gap_exceeds_configured_corridor` |
| 9116 | Search-only | search_only-1 | False | `non_closing` and `outside_lateral_corridor` |
| 9116 | Scenic | scenic_dsl-1 | False | `non_closing` and `outside_lateral_corridor` |

## Code trace

The projected-TTC implementation is in [src/verification/ttc.py](./src/verification/ttc.py). It returns no numeric TTC when:

1. the lateral center gap exceeds the configured 2.5-m corridor;
2. longitudinal closing speed is below or equal to 0.1 m/s;
3. axes or time predictions are invalid.

The simulator writes `ttc_s=None` and a status/reason in every raw sample at [src/carla_sim/simulator.py](./src/carla_sim/simulator.py).

The verifier excludes non-finite/nonnegative TTC values and sets `min_ttc_s=None` for the result when no finite projected-TTC row exists. The status precedence is finite, non-closing, outside corridor, no predicted conflict, invalid, then insufficient evidence. This is implemented in [src/verification/safety_verifier.py](./src/verification/safety_verifier.py).

The processed-analysis recomputation in [src/analysis/metrics.py](./src/analysis/metrics.py) and seed aggregation in [src/analysis/statistics.py](./src/analysis/statistics.py) preserve missing values and exclude them from TTC means. They do not replace missing values with zero.

## Defect classification

No genuine TTC-imputation or missing-metric implementation defect was found.

- Missingness is a valid “not in lateral corridor” or “not closing” result.
- Raw sample traces and result status/reason agree.
- Missingness is not introduced only by a dataframe or CSV conversion.
- Missing TTC does not cause a collision or false critical classification unless collision independently occurred.

No V3 source or metric change is justified. The experiment therefore does not need repetition for missing-TTC evidence alone.

## Reporting rule

For each seed/method report:

- valid completed denominator;
- finite TTC count;
- missing TTC count;
- missing-TTC reason counts;
- mean/median finite TTC;
- TTC-critical event count and denominator;
- explicit `N/A` if no finite values exist for a summary mean.
