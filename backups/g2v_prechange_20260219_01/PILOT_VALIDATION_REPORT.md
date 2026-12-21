# Pilot Validation Report

## Unit tests

The complete unit test suite passed:

- Before implementation: 44 passed.
- After the pre-pilot fixes: 56 passed.
- Command: `python -m pytest -q`

The suite includes:

- Variable-only diversity
- Exact and near duplicate detection
- Underrepresented-region novelty
- Feedback-compliant and fallback candidate selection
- Ollama timeout and cancellation
- Component safety metrics
- Failed/invalid runs not counted as completed simulations
- Existing experiment resume behavior
- Evidence-based safety relevance and missing-evidence behavior
- No future-outcome use in pre-simulation scoring
- Development/pilot/holdout seed protection and overlap rejection
- Consistent four-variable duplicate normalization

## Environment check

Environment validation on 2026-11-22 found:

- Ollama server available.
- `llama3.1:8b` available.
- Ollama JSON generation test passed.
- CARLA Python API unavailable under the active Python 3.13 environment.
- CARLA 0.9.15 requires the matching Python 3.7 API in the project's intended environment.
- No real CARLA server run was performed.

## Pilot status

Infrastructure-only unit and simulated-runner validation passed. A real CARLA/Ollama pilot could not complete because the active environment cannot import the CARLA 0.9.15 Python API.

The existing 250 final records and all `results/raw/final_seed_*` folders remain unchanged.

## Remaining issue

Install the official CARLA 0.9.15 Python 3.7 wheel in Python 3.7.9 and activate the matching virtual environment before a real pilot.

## Readiness decision

- Unit implementation: ready.
- Resume/failure logging: unit-tested.
- Real pilot: not completed.
- Full 30-seed experiment: not ready until the Python 3.7.9/CARLA environment and a real pilot pass.

The corrected CARLA pilot command is:

```powershell
python scripts/run_experiment.py --method all --runs 3 --target-completed 2 --seed 9001 --experiment-id pilot_improved_9001 --experiment-role pilot --config config/improved_proposed.yaml
```
