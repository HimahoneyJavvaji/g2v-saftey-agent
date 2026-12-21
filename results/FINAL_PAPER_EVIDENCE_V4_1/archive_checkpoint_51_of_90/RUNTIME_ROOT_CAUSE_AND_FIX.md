# Runtime root cause and fix status

**Status: evaluation blocked; CARLA streaming failure is not fully root-caused.**

## Previously identified V4.1 generation defect and repair

The original interrupted seed-9501 run (`g2v_v4_1_final_seed_9501`) had one valid completion, six generation-failed attempts, and an eighth attempt with no result because execution was stopped during generation. The primary verified V4.1 defect was raw verifier/CARLA telemetry entering the next LLM prompt after a collision. That prompt included 155 collision-event records (40,828 serialized feedback characters). Later responses echoed telemetry-shaped data and failed the strict `CutInScenario` schema. Traces also showed schema and feasibility rejections and Ollama timeouts.

The isolated V4.1 correction projects feedback/history to generation-relevant fields, states the exact `scenario_type="cut_in"` enum and schema example, classifies timeouts accurately, and fsyncs request-start/response/interruption traces. Regression coverage reproduces the original enum failure and verifies raw event data is excluded. No safety threshold, strict feasibility rule, scoring weight, or selection criterion changed. See the detailed [root-cause report](../../G2V_V4_1_RUNTIME_ROOT_CAUSE_REPORT.md).

## New fresh-evaluation failure: seed 9503

The fresh run `g2v_v4_1_repair_seed_9503` durably recorded an attempt start and generation trace. The trace shows five infeasible proposals rejected and one feasible proposal accepted. The CARLA runtime log then records repeated streaming-client connection refusals and a 60-second timeout destroying actor 252. The G2V attempt log has no `attempt_result`, and the run has no completion or summary. This attempt contributes **zero** valid simulations.

The observed failure is in CARLA streaming/execution, after generation and proposal validation. The lower-level trigger is unresolved: no Python traceback identifies the failed CARLA call, and no server-side log was preserved. A later CARLA RPC/version/map check passed, but that does not verify the streaming path at failure time. Ollama was reachable and the configured model was present during the later check.

No CARLA or algorithmic code change is justified by this evidence. We did not restart, rerun, or replace the failed attempt. The unmatched start and its CARLA/generation logs remain preserved. The run is halted because the execution and persistence outcome cannot be explained sufficiently to continue the pre-registered sequence reliably.

## Evidence paths

- Fresh interrupted attempt: `raw_fresh_g2v_v4_1/g2v_v4_1_repair_seed_9503/attempts.jsonl`
- Candidate generation/rejection trace: `raw_fresh_g2v_v4_1/g2v_v4_1_repair_seed_9503/generation_traces/attempt-0000-seed-950300.jsonl`
- Runtime log: `runtime_logs/g2v_v4_1_seed_9503.log`
- CARLA execution path: `src/carla_sim/simulator.py`, `CarlaSimulator.run`
- Attempt result persistence: `src/g2v_v4_1/runner.py`, `G2Vv41ExperimentRunner.run`

The partial experiment reached **51/90** valid completed simulations. The full five-seed comparison and final paper claims are not available.
