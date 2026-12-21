# CARLA Runtime Diagnosis and Validation

## Finding

The seed-9503 G2V attempt did not fail because the LLM proposal was malformed or because feasibility validation rejected it. Its generation trace contains six completed model responses: five were explicitly rejected by the frozen feasibility gate and one was accepted as feasible. The accepted candidate proceeded to CARLA; the simulator-side failure occurred later.

The strongest evidence identifies a CARLA server process crash as the immediate cause of the RPC and streaming outage. The Unreal crash context records `EXCEPTION_ACCESS_VIOLATION` while reading address `0x0000000000000000` in the game process (PID 16264). The matching CARLA 0.9.15 PDB resolves the game-thread call path through `FSkeletalMeshSceneProxy`, `UTaggedComponent::CreateSceneProxy`, `UWorld::SendAllEndOfFrameUpdates`, and `UReflectionCaptureComponent::UpdateReflectionCaptureContents`. The CARLA launcher subsequently started a new shipping process (PID 29556). The client log then records repeated streaming-client connection refusals and a 60,000 ms timeout while destroying actor 252.

This proves the server became unavailable and the client blocked during cleanup. It does **not** establish the lower-level trigger for the Unreal null dereference, nor prove that G2V generation, a particular scenario parameter, memory pressure, a driver, or an asset caused the crash. The crash context reports `bIsOOM=0`; its available-memory counters are zero and are not usable measurements. Its startup command line names Town01, while the experiment subsequently loads Town10HD_Opt; this startup argument alone is not evidence that the experiment ran on Town01.

## Reconstructed sequence

1. The source experiment had 51 valid completions: 45 baseline and 6 G2V-V4.1. Baselines had 3/3 for seeds 9501–9503; G2V-V4.1 had 3/3 for seeds 9501–9502 and no valid completion for seed 9503.
2. The seed-9503 generation trace `results/g2v_v4_1/g2v_v4_1_repair_seed_9503/generation_traces/attempt-0000-seed-950300.jsonl` records six LLM requests/responses, five feasibility rejections, and one `accepted_feasible` candidate. The accepted proposal is not evidence of a valid simulation.
3. CARLA execution started for that candidate. The server process crashed with the Unreal access violation. The client then logged streaming connection refusals; actor destruction waited for the unavailable simulator and timed out after 60 seconds.
4. The Python process terminated after writing the durable attempt start but before writing an `attempt_result`. The authoritative `attempts.jsonl` therefore contained one start-only record, not a completed simulation. No measurements or completion can be inferred from that record.
5. On authorized continuation, the runner appended an `interrupted` terminal record for that orphan, with null simulation and safety measurements, then appended a continuation marker and new attempt indices. It did not rewrite the old attempt or its trace. The continuation reached the frozen target for seed-9503 G2V-V4.1: three verifier-valid, CARLA-completed simulations were recorded across attempts 1–3. Attempt 2 completed its simulator run and verifier evaluation but its cut-in maneuver was incomplete; its collision and safety measurements remain recorded, and it is not described as a completed safe cut-in. Attempt 0 remains an interrupted non-completion. The summary records target reached, 3 valid verifications, 3 CARLA-completed simulations, and four terminal attempt results including the orphan interruption.

The requested descriptions “six generation failures” and “eight started/interrupted events” do not match the records in this exact seed-9503 experiment: the trace shows **five rejected proposals and one feasible proposal**, while the original experiment ledger had **one** start without a terminal record. The original attempt has now been terminalized as interrupted by the append-only continuation. Broader counts must be recomputed against their precise experiment IDs rather than inferred from these seed-9503 records.

## Failure classification

| Candidate source | Evidence-based conclusion |
|---|---|
| LLM communication | Not the cause of the original CARLA interruption: six responses were recorded and one feasible candidate was accepted. Model outputs did cause five explicit feasibility rejections. |
| Generation retry policy | Not the simulator outage cause. Retries were recorded; they did not bypass the feasibility gate. |
| Response parsing/schema | Not the accepted candidate's failure cause; the feasible candidate was parsed and accepted. |
| Scenario validation/feasibility | Functioned as configured. Five proposals were rejected; the accepted proposal passed the gate. |
| Candidate selection | No evidence that it selected an infeasible candidate. The failure occurred at simulator execution/cleanup. |
| CARLA handoff/execution | Execution began, then the CARLA server crashed. |
| RPC/streaming | The refusals are consistent with the server process being unavailable after the crash; they are not evidence of an LLM transport issue. |
| Timeout/cleanup | The 60-second actor-252 destroy timeout is a downstream blocking failure during cleanup after connectivity was lost. Earlier cleanup also stopped and destroyed actors in insertion order, so an attached listener could remain active while its parent vehicles were destroyed. |
| Trace persistence | The attempt start and generation trace were durable, but a process termination could leave a start without a terminal record. The continuation fix durably records such an orphan as interrupted; it never creates a completion. |

## Minimal infrastructure correction

`src/carla_sim/simulator.py` now uses `_cleanup_carla_actors` to:

- bound cleanup RPC calls with a five-second timeout and restore the configured timeout afterward;
- stop every stoppable actor/listener before destroying any actor;
- destroy unique actors in reverse spawn order and report duplicate cleanup requests;
- log stop/destroy failures and raise `CarlaExecutionError`, preventing a failed teardown from being reported as a successful execution.

`src/g2v_v4_1/runner.py` and `scripts/run_g2v_v4_1.py` add guarded, append-only continuation. The runner verifies experiment ID, seed, attempt budget, target, configuration bytes/hash, contiguous event indices, and trace availability. It terminalizes only the final durable start-only orphan as `interrupted`, leaves all measurement fields null, and records a continuation manifest before allocating later attempt indices.

No CARLA server code, G2V scoring, candidate selection, prompts, method definitions, feasibility constraints, safety thresholds, or evaluation metrics were changed. This client correction addresses the observed unbounded cleanup wait and unsafe listener/actor teardown order. It does not claim to repair the unresolved Unreal engine crash trigger.

## Regression and live validation

- Offline test suite after the correction: **266 passed**.
- Cleanup regression coverage exercises listener-first ordering, reverse/deduplicated destruction, bounded timeout, surfaced cleanup failure, and duplicate destruction prevention.
- Continuation regression coverage verifies that a legacy start-only attempt is terminalized as interrupted and prior evidence remains append-only.
- CARLA server/API confirmed as **0.9.15**; active world confirmed as **Town10HD_Opt**.
- Three repeated post-correction spawn/execute/cleanup cycles and one additional post-fix cycle each completed 300 samples. RPC and streaming listener availability was checked before/after; active streaming peers were observed during execution. All cycles left no dynamic actors, retained Town10HD_Opt, and restored asynchronous world settings.
- Ollama was checked separately: `llama3.1:8b` returned HTTP 200 and `OK`.
- Logs: `runtime_logs/carla_town10_stability_20261127T053200Z_c54ec2e1.jsonl` and `runtime_logs/carla_cleanup_fix_20261127T053933Z_c11def20.jsonl`.
- An earlier diagnostic smoke invocation accidentally loaded the default Town05 baseline configuration. It was stopped, its actor/world state was inspected, the CARLA world was restored to Town10HD_Opt and asynchronous mode, and its log was retained as `runtime_logs/carla_runtime_stability_20261127T053005Z_c1d2504e.jsonl`. It is explicitly excluded from the successful Town10 stability-cycle count and from experiment results.

These repeated successful cycles establish short-run stability under the tested setup, not immunity to a nondeterministic engine crash. During continuation, any new server crash, RPC loss, or cleanup error remains a stop condition; interrupted attempts remain failures and must be retained.

## Evidence locations

- Original client log: `runtime_logs/g2v_v4_1_seed_9503.log`
- Original Unreal crash context: `C:\Users\User\AppData\Local\CarlaUE4\Saved\Crashes\UE4CC-Windows-F072D2F44B259C0BD8E4C0999FC693FE_0000\CrashContext.runtime-xml`
- Original G2V attempt ledger and generation trace: `results/g2v_v4_1/g2v_v4_1_repair_seed_9503/`
- Append-only continuation ledger and manifest: same experiment directory; `continuation_001.json`

