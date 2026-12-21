# G2V-V4.1 Offline Test Report

## Results

All requested checks completed on the project environment, Python **3.7.9**, Pydantic **2.5.3**, and pytest **7.4.4**.

| Command | Result |
|---|---|
| `.\.venv\Scripts\python.exe -m pytest -q tests\test_g2v_v4_1.py tests\test_g2v_v4.py` | **54 passed, 0 failed, 0 skipped** |
| `.\.venv\Scripts\python.exe -m pytest -q tests` | **252 passed, 0 failed, 0 skipped** |
| `.\.venv\Scripts\python.exe -m compileall -q src\g2v_v4_1 tests\test_g2v_v4_1.py` | Passed on Python 3.7.9 |

The full suite includes the existing offline tests, unchanged V4 tests, and new V4.1 tests. No CARLA simulator or Ollama process was launched, and no real CARLA/Ollama endpoint was contacted. V4.1 generation tests use in-memory fake clients. The one transport-path test replaces `urlopen` with an in-memory response.

## Coverage by change

- **Maneuver/safety separation:** incomplete and failed maneuver with collision, critical TTC, and noncritical outcome; completed safe maneuver; distance violation without collision; threshold boundary cases; incomplete simulation; missing values; retained TTC/distance/collision/closing-speed details.
- **Evidence-aware `C`:** empty, one-positive, one-negative, mixed classes, collision/TTC positive despite failed maneuver, incomplete noncritical exclusion, missing-TTC exclusion, evidence counts, reproducible score and deterministic tie-break.
- **Feasibility and retry diagnostics:** exact 2.0 m rejected and strictly greater accepted; prompt equation, inequality, and all bounds; retry reason/gap/actual parameter values; malformed raw response preservation; invalid parameters retained with rejection reason; separate call/response/rejection/retry accounting.
- **Scenario IDs:** deterministic ID function, same-seed generation reproducibility, distinct inputs, numeric/missing LLM IDs ignored and replaced, strict parameter validation retained.
- **Region score:** neutral `R=0.5`, version/status reporting, unchanged weights, and synthetic ranking fixtures.
- **Strict pipeline:** infeasible generated proposals are not returned; mutations and fallback candidates are validated; selection filters infeasible scenarios and revalidates the winner; final simulator handoff rejects infeasible input before the injected simulator is called.
- **Persistence and Python compatibility:** append-only JSONL trace writes, refusing to reuse an existing trace path, mocked raw Ollama text, and Python 3.7.9 compilation.

No experiment output or measured simulation result was produced by these tests.
