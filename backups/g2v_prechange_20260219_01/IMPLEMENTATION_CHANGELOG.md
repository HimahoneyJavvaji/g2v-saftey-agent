# Implementation Changelog

## Measurement, logging, and classification corrections

- `src/verification/ttc.py`: preserved legacy projected TTC and added constant-velocity oriented-rectangle cut-in conflict prediction with TTC status/reason.
- `src/verification/distance.py`: preserved Euclidean centre distance and added oriented bounding-box SAT clearance.
- `src/verification/safety_verifier.py`: added UNKNOWN risk, TTC status/reason, clearance, lane-transition, cut-in completion, and speed-error fields.
- `src/carla_sim/simulator.py`: added per-tick positions, headings, lane IDs, relative gaps, TTC status, target/actual speeds, bbox clearance, and lane-transition state.
- `src/carla_sim/cut_in.py`: existing lane-transition controller remains; no algorithm change was made.
- `src/experiments/runner.py`: result JSON now preserves all new fields, and strict JSON prevents NaN/Infinity serialization.
- `src/analysis/metrics.py`: added bbox clearance and UNKNOWN/cut-in-completion summaries.
- `config/` files: no configuration values changed.
- Existing experiment folders were not modified.

## Pre-pilot methodology fixes

- `src/scenario/feedback_generator.py`: replaced parameter-change-magnitude relevance with evidence-based relevance from previous completed verification. Added evidence status and trace fields.
- `src/experiments/runner.py`: passes prior verification into candidate scoring and records experiment role plus role-matched resume metadata.
- `src/config_loader.py`: added seed-group overlap validation and holdout-role validation.
- `src/feedback/memory.py`: unified legacy and improved duplicate normalization onto the four variable parameters.
- `scripts/run_experiment.py`: added `--experiment-role` validation and holdout/pilot/development role enforcement.
- `config/improved_proposed.yaml`: added development/pilot/holdout ranges and holdout freeze protection.
- `tests/test_improved_proposed.py`: added evidence, no-leakage, seed protection, and overlap tests.

## Modified files

- `src/feedback/memory.py`: added variable-only normalized distances, novelty, exact/near duplicate helpers, and underrepresented-region scores.
- `src/feedback/diagnosis.py`: added traceable collision/TTC/distance/closing-speed signals and contributing parameters.
- `src/scenario/feedback_generator.py`: added weighted candidate selection and auditable selection decisions.
- `src/scenario/llm_generator.py`: added configurable candidate-generation limit.
- `src/llm/client.py`: added explicit cancellation and timeout error handling.
- `src/experiments/runner.py`: added proposed/FGBM novelty-aware selection, end-to-end generation timeout, candidate provenance, and configurable config source.
- `src/analysis/metrics.py`: corrected variable-only diversity and added component safety and robust generation-time metrics.
- `src/analysis/statistics.py`: added TTC-critical and minimum-distance violation seed metrics and robust generation-time fields.
- `scripts/run_experiment.py`: added `--config` for a separate improved-Proposed configuration.
- `tests/test_metrics.py`: added component safety-rate coverage.
- `tests/test_improved_proposed.py`: added novelty, duplicate, timeout, cancellation, diversity, and failed-attempt tests.

## Added files

- `config/improved_proposed.yaml`
- `ALGORITHM_IMPROVEMENTS.md`
- `UPDATED_EXPERIMENT_PROTOCOL.md`
- `IMPLEMENTATION_CHANGELOG.md`
- `PILOT_VALIDATION_REPORT.md`

## Preserved files

- Existing result folders under `results/raw/` were not modified.
- Existing 250 final result records were not modified.
- Existing Random, Search-Only, Independent LLM scenario constraints and implementations were not altered.

## Backup

Before editing, source, tests, scripts, docs, configuration, and audit/report files were copied to:

`C:\Users\User\.copilot\session-state\ec3263e0-3f7a-48ec-9252-74b3886a128f\files\pre_improvement_backup`
