# Final V3 Prelaunch Audit

**Audit date:** 2026-11-26

**V4 snapshot:** `backups/g2v_final_v3_prelaunch_v4_20261126T142208Z`

**V4 manifest SHA-256:** `84130f76c0d5428dd9e530316c2d467ac4cd7d58d3f7c45f536197ecdc6960dd`

**Status:** ready for protocol review; no final experiment launched

## Preservation

- Calibration 9115–9117 directories are preserved.
- Seed 9111 has 66 files and was not resumed or modified.
- Earlier holdout 4201–4208 directories are preserved and excluded from V3 analysis.
- No historical raw or processed result was deleted or overwritten.

## Frozen implementation

The live V3 implementation matches the post-correction snapshot. Relevant source/config hashes:

- Live/V4 config with `final_v3`: `94328322538863a6653466361cdd31d4bcc239b9e6f5e2981fe31e0158e6e1c1`
- `src/scenario/feasibility.py`: `f5a214f1ef9cf5babef37cbb88305b7181989d17bbcd80a531a17f3bfaf238ee`
- `src/scenario/feedback_generator.py`: `b02f1f40a2a13c81222770ff838c67c3059cf772f7739000807bc767dc8c3d27`
- `src/experiments/runner.py`: `b577834e81f4df0784ca2fb98e9155c37d6ca45cca0d2f6f4e89a1aad1c0ef4d`
- `src/scenario/llm_generator.py`: `218d4fc3d636838a358a2afc1fba8c2163e440edcf5e0d001a4eba08946d67e6`

## Final-role registration

- Added explicit `final_v3` role to config and validation.
- Exact range: `[4301, 4330]`.
- CLI recognizes `--experiment-role final_v3`.
- Existing roles remain unchanged:
  - development `[8001, 8010]`
  - pilot `[9111, 9117]`
  - holdout `[4201, 4230]`
- Outside-range and cross-role checks pass.

## Calibration validation

- 9115: 18 valid completions, 21 outer attempt rows, 3 generation failures (Independent LLM 2; Scenic-inspired 1).
- 9116: 18 valid completions, 1 generation failure.
- 9117: 18 valid completions, 0 generation failures.
- Across calibration: 54 valid completions, 58 outer attempts, 4 generation failures, 0 CARLA failures.
- Pool ID: `ebfd6786fd22c391` in all three calibration seeds.
- No final experiment was launched.

## TTC missingness

Missing TTC is legitimate and traceable to raw `outside_lateral_corridor` or `non_closing` status/reason pairs. It is not imputed or fabricated. No TTC defect requires a V3 correction or repeated calibration.

## Primary endpoint consistency

The primary endpoint is consistently:

`collision OR (finite projected TTC AND projected TTC < 1.0 s)`

The runner/safety verifier does not fill missing TTC with zero. Collision and critical-scenario discovery coincide in some seed rows and must be reported with overlap rather than two independent positive findings.

## Seed allocation

Final candidates 4301–4330 and experiment IDs were checked and have no existing raw directories.

The project now registers `final_v3` in the frozen configuration with exact range `[4301, 4330]`. It remains separate from development `[8001, 8010]`, pilot `[9111, 9117]`, and holdout `[4201, 4230]`. Launch must use `--experiment-role final_v3`.

## Sample-size assessment

Three calibration seeds are insufficient for reliable power estimation or a confirmatory claim. Thirty fresh seeds are a practical conservative staged target, not claimed to guarantee 80% power.

## Offline validation

- Complete offline suite: 198 passed (verified 2026-11-26)
- Python compilation: passed
- V3 G2V and feasibility regressions: passed

## Preconditions before execution

1. Approve [FINAL_EXPERIMENT_PROTOCOL_V3.md](./FINAL_EXPERIMENT_PROTOCOL_V3.md).
2. Freeze the updated config hash with exact `final_v3` range `[4301, 4330]`.
3. Recreate each exact experiment directory only at launch.
4. Verify every directory is absent immediately before launch.
5. Freeze a V4/prelaunch snapshot of the final reviewed config and source.
6. Verify pool identity before actor spawning.

No experiment is authorized or launched by this audit.
