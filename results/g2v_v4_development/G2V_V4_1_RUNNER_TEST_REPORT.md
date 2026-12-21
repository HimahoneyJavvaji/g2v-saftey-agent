# G2V-V4.1 Runner Test Report

## Environment and commands

Python environment: Python 3.7.9.

Focused V4.1 runner/core tests:

```powershell
.\.venv\Scripts\python.exe -m pytest -q tests\test_g2v_v4_1_runner.py tests\test_g2v_v4_1.py
```

Result: **46 passed, 0 failed, 0 skipped**.

Complete offline test suite:

```powershell
.\.venv\Scripts\python.exe -m pytest -q tests
```

Result: **257 passed, 0 failed, 0 skipped** in 7.21 seconds.

Both commands ran using the project Python 3.7.9 environment.

## Runner integration coverage

The five new runner tests collectively cover:

- A three-attempt fake end-to-end run: exact config snapshot/hash, durable
  per-attempt generation traces, candidate IDs, verifier output, result
  persistence, and feedback propagation from an incomplete maneuver into the
  next generation prompt. Missing TTC, distance, and closing-speed values
  remain unavailable, and the incomplete maneuver is not labeled completed-safe.
- Malformed LLM responses: all six rejection responses and three second-call
  retries are preserved, with retry accounting and no-simulator behavior
  checked. Reusing an experiment ID refuses overwrite and leaves existing
  evidence byte-for-byte unchanged.
- A simulator exception is durably logged without fabricated measurements.
- An infeasible selected candidate is rejected before the execution handoff;
  the fake simulator is not called.
- CLI execution requires the explicit `--run` flag.

The integration tests use fake LLM and simulator interfaces. The full suite
also uses offline fakes/mocks for CARLA-related tests. No CARLA process was
launched, no Ollama request was made, and no pilot or full experiment was run.
