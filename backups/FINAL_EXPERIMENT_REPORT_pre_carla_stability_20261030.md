# Final experiment report

## 1. Summary

The project was audited, repaired for Python 3.7 compatibility, and validated for package-level correctness. The core implementation already contained the five requested methods: random generation, search-only mutation, independent LLM generation, proposed LLM + verification feedback, and feedback-guided bounded mutation (FGBM).

The codebase was then brought into a reproducible Windows setup using Python 3.7 and the official CARLA 0.9.15 wheel for the local simulator build. The project unit suite passes, Ollama is reachable and the llama3.1:8b model is present, but real CARLA simulation could not be completed in this environment because the CARLA server never reached the configured RPC port.

No synthetic or fabricated simulation results were generated.

## 2. Original project problems identified

1. The project metadata and requirement set were incompatible with the actual local simulator: the official CARLA 0.9.15 release is a CPython 3.7 build, while the repository had drifted toward Python 3.13/3.14 assumptions.
2. The `requirements.txt` attempted to install a generic PyPI `carla` package rather than the local CARLA wheel distributed with the Windows build.
3. The environment used modern Python syntax (`list[...]`, `tuple[...]`, `importlib.metadata`) that is not valid on Python 3.7, which broke imports and collection.
4. The Ollama Python client was treated as a required package, while the code already uses the local HTTP API and can run without the Python SDK being present.
5. The project logic is real and methodologically coherent, but it cannot produce valid CARLA scenario results until the simulator itself is reachable.

## 3. Files modified and created

### Modified files

- `requirements.txt`
- `README.md`
- `scripts/check_environment.py`
- `src/config_loader.py`
- `src/experiments/runner.py`
- `src/feedback/memory.py`
- `src/verification/ttc.py`

### New files

- `run_all.bat`
- `FINAL_EXPERIMENT_REPORT.md`

## 4. Environment configuration

- Operating system: Windows
- Python runtime used for validation: Python 3.7.9
- CARLA installation: `C:\Users\User\Downloads\CARLA_0.9.15\WindowsNoEditor`
- Matching wheel: `C:\Users\User\Downloads\CARLA_0.9.15\WindowsNoEditor\PythonAPI\carla\dist\carla-0.9.15-cp37-cp37m-win_amd64.whl`
- Virtual environment: `.venv`
- Ollama service: reachable at `http://127.0.0.1:11434`
- Llama model available: `llama3.1:8b`

## 5. Python / CARLA compatibility

The project is now configured to use Python 3.7 because the official CARLA wheel is compiled against CPython 3.7. The generic 3.13/3.14 interpreter was not compatible with the local simulator and was therefore not used for the project runtime.

This was a real compatibility issue, not a theoretical concern: the CARLA build in this environment includes a CPython 3.7 wheel, and CARLA no longer functions with the unsupported Python 3.13/3.14 setup.

## 6. Unit test results

Command run:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Evidence: `28 passed in 1.12s`.

## 7. CARLA connection status

Command run:

```powershell
.\.venv\Scripts\python.exe scripts/check_environment.py
```

Result:

- Python package checks: PASS
- CARLA Python API import: PASS
- Ollama server status: PASS
- Llama model detection: PASS
- CARLA server connection: FAIL

Exact failure seen:

```text
FAIL CARLA server: CARLA server connection failed: time-out of 60000ms while waiting for the simulator, make sure the simulator is ready and connected to 127.0.0.1:2000
```

The CARLA process was started manually, but it never opened the expected RPC port and therefore did not become ready for client connections.

## 8. Ollama and Llama status

- Ollama service reachable: yes
- `llama3.1:8b` present: yes
- LLM HTTP API fallback works: yes

This means the project is ready for LLM-based scenario generation as soon as the simulator is available.

## 9. Execution status of all five methods

The project code includes all five methods:

1. Random scenario generation
2. Search-only scenario generation
3. Independent LLM generation
4. Proposed LLM + verification feedback
5. FGBM feedback-guided bounded mutation

However, no actual simulation rows could be produced because the CARLA simulator never became reachable. Therefore, no method completed a genuine CARLA-backed run in this environment.

## 10. Successful and failed simulation counts

Actual counts:

- Completed simulations: 0
- Failed simulations: 0 attempted at runtime because no CARLA server was available
- Environment-level failure: CARLA server was not reachable on port 2000

No fabricated simulation counts were recorded.

## 11. Final metric values

No valid local experiment results exist because the simulator did not start. As a result, there are no trustworthy values for:

- Critical Scenario Discovery Rate
- Collision Rate
- Minimum TTC
- Minimum Distance
- Scenario Redundancy
- Diversity
- Validity Rate
- Completion Rate
- Runtime

These values are intentionally absent rather than invented.

## 12. Statistical comparison

No statistical comparison is valid without CARLA-based simulation data. This report does not produce or claim significance values for the local methods.

## 13. Graphs and CSV outputs

No genuine experiment graph or CSV files were produced because no CARLA simulation was successfully executed. This is a limitation of the runtime environment, not an omission in the project code.

## 14. Remaining limitations

- CARLA 0.9.15 is installed locally but could not be made to serve on port 2000 from this environment.
- The project logic is ready, but the simulator backend is not active.
- The research comparison tables and experiment results will require a working CARLA desktop/server environment.

## 15. Exact reproduction command

```powershell
cd "C:\Users\User\Downloads\av_safety_agent_expanded_comparison\av_safety_agent"
.\.venv\Scripts\Activate.ps1
python scripts/check_environment.py
python -m pytest -q
python scripts/test_carla_connection.py
python scripts/test_llm.py
python scripts/run_experiment.py --method all --runs 5 --seed 42
```

If the CARLA server is started successfully, the project will continue to execute all five methods and produce the required CSV and graph outputs. If the server remains unavailable, the project will still report the failure transparently rather than fabricating results.
