# Final V3 Integrity Report

**Status:** verification only; no experiment, CARLA, or Ollama process was launched.

## Actual live configuration hash

`94328322538863a6653466361cdd31d4bcc239b9e6f5e2981fe31e0158e6e1c1`

This is the hash of `config/pilot_g2v_spawn_pool_v2.yaml` after the `final_v3` role registration.

## V4 snapshot manifest

- Snapshot: `backups/g2v_final_v3_prelaunch_v4_20261126T142208Z`
- Manifest file: `checksum_manifest.json`
- Actual manifest contents: 310 entries
- Actual manifest SHA-256: `4c2f1679b567745b35e1572ecd552bae5505dff456407ad4f4c22197acbeed67`
- Recorded manifest SHA-256: matches.

## Source and configuration comparison

The live file, V4 snapshot file, and manifest hash all match for:

- `config/pilot_g2v_spawn_pool_v2.yaml`
- `src/config_loader.py`
- `scripts/run_experiment.py`
- `src/scenario/feasibility.py`
- `src/scenario/feedback_generator.py`
- `src/experiments/runner.py`
- `src/scenario/llm_generator.py`
- `tests/test_pilot_g2v_config.py`

The V3 feasibility, feedback, runner, and LLM implementation hashes are unchanged. Only the final-role configuration and role-validation files were modified to register `final_v3`.

## Test count

The actual latest full offline suite result is:

**198 passed**

The earlier 191-test count was stale. The updated audit and role-registration report now state 198.

## Seed allocation

- 30 rows in `FINAL_SEED_ALLOCATION.csv`
- Exact seeds 4301–4330
- 30 unique experiment IDs
- Every CSV role is `final_v3`
- 0 allocated directories currently exist

The 30-seed allocation is fixed. It is not an adaptive stopping, extension, or replacement policy.

## Launch arguments

The protocol and report use:

`--experiment-role final_v3`

with:

`--config config\pilot_g2v_spawn_pool_v2.yaml`

## Remaining blockers

No remaining role-registration or source-integrity blocker is identified.

The only remaining protocol gates are independent review and approval: final seed freeze, exact directory creation, pool verification before actor spawning, and CARLA/Ollama availability.
