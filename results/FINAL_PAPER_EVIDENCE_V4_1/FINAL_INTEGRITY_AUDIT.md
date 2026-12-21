# Final integrity audit

## Completion and identity

- Methods: exactly six registered methods; no legacy seventh method.
- Seeds: 9501, 9502, 9503, 9504, 9505.
- Expected and observed: three valid completed simulations per method–seed cell; 30/30 cells met target; 90/90 valid completed simulations.
- Each seed contains 18 valid simulations.
- Valid scenario IDs: 90; duplicate valid scenario IDs: 0.
- G2V: 15 valid completions from 16 outer attempts. The original seed-9503 start-only attempt is durably terminalized as interrupted with null measurements and excluded from valid-run outcome denominators.
- All methods have 15/15 valid completions. Baseline generation failures: 14 total (Independent LLM 8, Scenic DSL 4, ChatScene 2). G2V rejected-response, retry, and interruption counts remain separate.

These machine checks are also recorded in [INTEGRITY_CHECKS.json](./INTEGRITY_CHECKS.json). Metric numerators and denominators, finite-value counts, null handling, per-seed observations, and pooled values are in the respective CSVs and [FINAL_METRIC_DEFINITIONS.md](./FINAL_METRIC_DEFINITIONS.md). The statistical CSV contains five paired seed observations per comparison; no Holm-adjusted result is below 0.05.

## Evidence preservation and reproducibility

- Original partial checkpoint, frozen protocol, historical V3/V4 evidence, source, configurations, and raw experiment records were preserved. The 51/90 checkpoint files were copied to `archive_checkpoint_51_of_90/`; they are not substituted for the final results.
- Raw final snapshots are under `raw_final_baselines/` and `raw_final_g2v_v4_1/`. An independent current directory-by-directory SHA-256 comparison confirmed all 10 copied experiment directories match their live source directories with no missing, extra, or differing files.
- Final aggregate tables and figures can be regenerated from those snapshots with [generate_final_evidence.py](./generate_final_evidence.py).
- Independent recalculation from the raw baseline CSVs and G2V attempt ledgers confirmed all 90 valid completions, 90 unique IDs, all 30 target cells, pooled attempts, collision/critical and frozen-feasibility counts, finite TTC counts/means, distance-threshold counts, maneuver counts, and all 30 per-seed safety and diversity rows.
- The 315 statistical rows (63 numeric metrics × 5 baselines) were independently recomputed from per-seed tables using exact signed-rank permutations with tied ranks and the frozen Holm correction within each metric; all p-values and adjusted values matched. Thirty-five unsupported comparisons are marked not estimable; no adjusted p-value is below 0.05 (minimum adjusted p = 0.3125).
- The three final figures were regenerated from the final tables and visually checked. All six methods and five seeds are present; the collision plot explicitly labels genuine 0% cells instead of making them appear missing.
- `SHA256SUMS.txt` contains 707 verified entries for final evidence, raw snapshots, and the root-level runtime report; the manifest itself is excluded to avoid self-reference. `SOURCE_AND_CONFIGURATION_HASHES.txt` separately records 36 frozen configuration and analysis/runtime source hashes. Both manifests were regenerated after final documentation changes and validated.
- No raw records or historical evidence were deleted or edited during finalization. One initial G2V CARLA interruption remains preserved as an unsuccessful attempt, not hidden or counted.

## Validation and limitations

The complete offline suite passed **266 tests** after the final evidence generator and figures were updated. The generator reported `COMPLETE_INTEGRITY_CHECKS_PASS`, 90/90, 30/30 cells at target, unique result/scenario IDs, and no shortfall. Independent raw-to-summary and exact statistical audits passed. Live validation recorded four CARLA 0.9.15/Town10HD_Opt stability cycles (300 samples each) and a separate successful Ollama `llama3.1:8b` request. The initiating Unreal engine crash trigger remains unknown even though the client cleanup mitigation was validated.

**Statistical limitation:** five paired seeds provide low power. No corrected comparison is statistically significant; no superiority claim is supported. G2V generation-duration traces and equivalent baseline candidate-level feasibility rejection traces are unavailable, so those metrics are N/A. Seven of the 15 valid G2V simulations have incomplete maneuvers; they are not claimed as safe completed cut-ins. Classification metrics are not computed because shared independent ground truth is absent.
