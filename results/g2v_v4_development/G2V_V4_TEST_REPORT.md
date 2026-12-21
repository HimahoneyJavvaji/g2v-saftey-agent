# G2V-V4 Test Report

## Test scope

Tests use the project's Python 3.7.9 virtual environment. CARLA, Ollama, and real vehicle simulations are not mocked into experiment results; mocked LLMs appear only in isolated unit/integration tests. The full offline suite is run before any pilot preflight or CARLA execution.

## Focused coverage

`tests/test_g2v_v4.py` covers:

- Distinct safe, critical, collision, invalid, and unknown-TTC feedback behavior; no missing-TTC imputation.
- Propagation of a prior structured verifier outcome and scenario parameters into the next LLM prompt.
- Strict `> 2.0 m` feasibility at mutation, selector, fallback, and immediate pre-CARLA call sites.
- Rejection trace for infeasible bounded mutations and fallback candidates.
- Canonical fingerprints and normalized-L1 near-duplicate detection.
- Malformed JSON, invalid schema/bounds, bounded retries, error categories, and retained failure traces.
- Seed-based scenario ID reproducibility and retry-derived generation reliability.
- Deterministic multi-objective scores and their exact component outputs.
- Pilot metric denominator and primary safety-metric calculations.
- Frozen pilot seed/budget/weight configuration.

Related existing regression tests cover the shared feasibility boundary and six-method gate, V3 feedback trace behavior, and existing LLM generator retry/schema behavior. No V3 test or implementation was changed for V4.

## Results

Focused command:

```text
.\.venv\Scripts\python.exe -m pytest -q tests\test_g2v_v4.py tests\test_joint_kinematic_feasibility.py tests\test_proposed_feedback_trace.py tests\test_llm_generator.py
```

Result: **42 passed**.

Full suite:

```text
.\.venv\Scripts\python.exe -m pytest -q
```

Result: **211 passed**.

The Pylance MCP syntax service was unavailable in the workspace. Python 3.7.9 execution of the focused and full suites confirms the V4 modules and pilot runner parse, import, and execute in the target runtime.

The non-executing pilot preflight also succeeded: CARLA RPC was reachable for Town10HD_Opt, and the configured Ollama endpoint reported the required `llama3.1:8b` model. This checks endpoint/model availability only; it is not a CARLA result.

## Not run

- No full experiment.
- No claim of improved discovery, reliability, safety, or diversity.

