# An LLM-Driven Generative-to-Verification Framework for Closed-Loop Safety Validation of Autonomous Vehicles

This project tests whether safety-verification-guided semantic mutation discovers more critical and less redundant vehicle cut-in scenarios than random generation and independent LLM generation under the same CARLA simulation budget. The code does not contain fallback simulation or fabricated results. A successful result row exists only after a CARLA execution returns measured vehicle data.

## Architecture and methods

The loop is scenario requirement -> candidate generation -> Pydantic validation -> CARLA -> measured safety verification -> diagnosis -> mutation feedback. The active comparison has exactly six methods: `random`, `search_only`, `llm_only`, `scenic_dsl`, `chatscene`, and `proposed`. The Scenic and ChatScene adapters are explicitly documented inspired adaptations, not exact reproductions. Historical FGBM source and results remain available for traceability but are excluded from active experiments and analysis.

This is a simulation-based safety scenario generation experiment, not a production autonomous-driving controller. The ego vehicle uses CARLA Traffic Manager, and the NPC uses a deliberately simple lateral steering controller for a controlled cut-in.

## Installation on Windows PowerShell

```powershell
Set-Location C:\Users\User\Downloads\av_safety_agent_expanded_comparison\av_safety_agent
py -3.7 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip setuptools wheel
python -m pip install -r requirements.txt
python -m pip install "C:\Users\User\Downloads\CARLA_0.9.15\WindowsNoEditor\PythonAPI\carla\dist\carla-0.9.15-cp37-cp37m-win_amd64.whl"
```

The project is intentionally pinned to Python 3.7 because the official CARLA 0.9.15 wheel is compiled for CPython 3.7. The generic PyPI `carla` package is not the correct installation for this simulator build and was removed from the project dependency set.

Install the CARLA Python API version matching the CARLA server package. The project imports CARLA lazily and reports the installed/server versions during the environment check; it does not claim a version that has not been verified on the local machine.

## CARLA setup

1. Install and unpack a CARLA release on Windows.
2. Start the server in a separate PowerShell window, for example `CarlaUE4.exe -quality-level=Epic -carla-rpc-port=2000`.
3. Install the matching `carla` wheel into the active virtual environment.
4. Set `config/config.yaml` host, port, town, blueprints, and fixed step if needed.
5. Run `python scripts/test_carla_connection.py`.

The simulator enables synchronous mode and restores the original world settings after each run. TTC uses a projected longitudinal gap and is only reported when the vehicles enter a configured lateral conflict corridor; this remains a simplified TTC surrogate rather than a full collision predictor. Ego speed is mapped to CARLA Traffic Manager relative to the road speed limit, so actual measured speeds should still be checked in the run logs. Actors are destroyed in a `finally` block. Spawn locations are selected from the configured map spawn points; the simplified controller is intentionally documented because this experiment studies scenario discovery, not lane-level production control.

## Ollama and Llama setup

Install Ollama for Windows, start its service, and pull the configured model:

```powershell
ollama pull llama3.1:8b
ollama list
python scripts/test_llm.py
```

Change `ollama.host` or `ollama.model` in `config/config.yaml` if required. LLM methods fail clearly when the package, server, model, response, or JSON validation is unavailable. Ollama is never used to calculate safety metrics.

## Checks and experiments

```powershell
python scripts/check_environment.py
python scripts/test_carla_connection.py
python scripts/test_llm.py
python scripts/run_single_scenario.py
```

The final frozen protocol targets six methods, five independent seeds, and 10 valid completed simulations per method per seed, with a shared cap of 12 attempts per method/seed. See `FINAL_EXPERIMENT_CONFIG.json` and `docs/experiment_protocol.md`. The previous pilot and development experiments are not part of the final evaluation.

```powershell
python scripts/run_experiment.py --method all --runs 12 --target-completed 10 --seed 4101 --experiment-id final_seed_4101
python scripts/run_experiment.py --method all --runs 12 --target-completed 10 --seed 4101 --experiment-id final_seed_4101 --resume
```

Run the same command for seeds 4102 through 4105 with matching experiment IDs. Resume only with the same ID, seed, and archived configuration. The CLI rejects a resume with a different seed or config. Run one method independently with `--method random`, `--method search_only`, `--method llm_only`, `--method scenic_dsl`, `--method chatscene`, or `--method proposed`. The root `python run_experiment.py ...` wrapper is equivalent.

## Results and analysis

Raw artifacts are written to `results/raw/<experiment-id>/`: `results.csv`, attempt outcomes, durable `attempt_events.jsonl`, a scenario/verification JSON plus per-tick CARLA trace for each recorded simulation, method-isolated memory, archived config, runtime metadata, and per-method elapsed time. Processed tables and figures are stored under the experiment folder so a later run does not overwrite earlier artifacts. Resume skips terminal attempt indices and records attempts orphaned by a process interruption.

The metrics include critical discovery, collision and safety-violation rates; finite minimum TTC and minimum distance; redundancy and effective parameter-space diversity; scenario validity; CARLA/valid completion; generation and simulation time; retries; fallback; and unique parameter vectors. Traffic density is a fixed metadata label; no background traffic is spawned. Parameter-space diversity is not semantic diversity. Statistical comparisons use seed-level paired metrics; one or two seeds are explicitly insufficient, and five seeds remain low-powered.

## Scientific integrity and reproducibility

Bounds, thresholds, seeds, model, town, and fixed timestep are configuration values. Each experiment snapshots the configuration and records run IDs, seeds, method, validity, failures, and LLM success. Failed CARLA or Ollama calls are logged and excluded from successful result rows rather than converted into data. Do not change thresholds after inspecting final results. Retain raw CSV/JSON, the configuration snapshot, logs, processed tables, figures, software versions, and the exact commit or source archive used for the paper.

## Troubleshooting

- `CARLA Python API is unavailable`: install the wheel matching the server and activate the intended virtual environment.
- `CARLA server connection failed`: start CARLA, check the configured host/port, and ensure the port is not blocked.
- No vehicle blueprint or spawn point: choose a valid town and blueprint names from the running CARLA release.
- Ollama request failed: start Ollama, verify `ollama list`, and match `ollama.host`.
- Malformed or invalid LLM JSON: inspect the log; the client retries and then fails the run without fabricating a scenario.
- Empty analysis input: verify the experiment ID and that CARLA completed at least one run.

## Limitations

Only cut-in scenarios are implemented. Lane deviation is currently recorded as zero by the simplified controller and should be replaced with map-waypoint measurement before interpreting that metric. CARLA map spawn-point selection is a controlled prototype, not a complete traffic-scene generator. Results depend on the installed CARLA build, map, vehicle blueprints, and Ollama model. The experiment must determine the research question; the implementation assumes no positive outcome.


## Expanded comparison plan (important for publication)

The active runner includes exactly six executable methods: random, search-only, independent LLM, Scenic-inspired DSL, ChatScene-inspired knowledge-enabled generation, and proposed G2V. Historical FGBM source and results are retained for traceability but excluded from active registries, new experiments, analysis, and manuscript comparisons. The two literature adapters are **not exact reimplementations** of the published methods because their original required components are unavailable here.

Recommended first pilot: `python scripts/run_experiment.py --method all --runs 5 --seed 42`. After the environment check and pilot succeed, use equal budgets (for example, 30–50 requested scenarios per method), multiple seeds if feasible, and report completion/invalid attempts as well as safety metrics. The `search_only` baseline uses the same bounded mutation helper as a transparent search baseline; it is a simplified search method, not a reproduction of a specific paper.
