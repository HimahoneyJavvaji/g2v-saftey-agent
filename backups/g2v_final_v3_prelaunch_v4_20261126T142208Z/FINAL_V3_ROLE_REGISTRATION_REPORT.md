# Final V3 Role Registration Report

**Date:** 2026-11-26

## Configuration changes

- Added `final_v3` to `seed_roles` in `config/pilot_g2v_spawn_pool_v2.yaml`.
- The exact final range is `[4301, 4330]`.
- Existing development `[8001, 8010]`, pilot `[9111, 9117]`, and holdout `[4201, 4230]` mappings are unchanged.
- Added `final_v3` to `validate_seed_groups()`, the seed-role allowlist in `validate_experiment_seed()`, and the CLI `--experiment-role` choices.
- Updated the runner indirectly through the shared validation functions; no experiment implementation or G2V algorithm logic was changed.

## Validation tests

Added tests in [tests/test_pilot_g2v_config.py](./tests/test_pilot_g2v_config.py):

- all 4301–4330 seeds accept under `final_v3`;
- 4300, 4331, 4201, 9115, and 8001 reject under `final_v3`;
- pilot and holdout mappings remain unchanged;
- existing development/pilot/holdout seed validation remains valid.

## Test results

- Focused role/config tests: 30 passed.
- Full offline test suite: 198 passed (verified 2026-11-26).
- Python compilation: passed.
- Targeted historical G2V/feasibility suite: 42 passed earlier in the V3 prelaunch sequence.

## Hashes

- `config/pilot_g2v_spawn_pool_v2.yaml`: `94328322538863a6653466361cdd31d4bcc239b9e6f5e2981fe31e0158e6e1c1`
- `src/config_loader.py`: `ffad0f382b30457ea80f5c085832c131b26528153e350eb08217da38cfeccd82`
- `scripts/run_experiment.py`: `60ab18a9e5861538ec73fcf2839ca810d429bdab1ce5502b43c035d03b0c1133`
- `src/scenario/feasibility.py`: `f5a214f1ef9cf5babef37cbb88305b7181989d17bbcd80a531a17f3bfaf238ee`
- `src/scenario/feedback_generator.py`: `b02f1f40a2a13c81222770ff838c67c3059cf772f7739000807bc767dc8c3d27`
- `src/experiments/runner.py`: `b577834e81f4df0784ca2fb98e9155c37d6ca45cca0d2f6f4e89a1aad1c0ef4d`
- `src/scenario/llm_generator.py`: `218d4fc3d636838a358a2afc1fba8c2163e440edcf5e0d001a4eba08946d67e6`
- `tests/test_pilot_g2v_config.py`: `9fb306989af62f7f0dad5d82cb9fc6d303809fbe7371d1483c7e867173ebb5`

## V4 snapshot

- Snapshot: `backups/g2v_final_v3_prelaunch_v4_20261126T142208Z`
- Manifest SHA-256: `84130f76c0d5428dd9e530316c2d467ac4cd7d58d3f7c45f536197ecdc6960dd`

## Preservation

- 9115–9117 calibration directories remain unchanged.
- 9111 remains at 66 files.
- 4201–4208 earlier holdout directories remain separate and unchanged.
- No G2V, TTC, verifier, feasibility threshold, candidate weight, or method implementation was modified.
- No CARLA, Ollama, or experiment was launched.

## Exact future launch command pattern

Use one command per seed:

```powershell
python scripts\run_experiment.py --method all --runs 5 --target-completed 3 --seed SEED --experiment-role final_v3 --experiment-id EXPERIMENT_ID --config config\pilot_g2v_spawn_pool_v2.yaml
```

No command is executed by this registration.
