# G2V-V4.1 Runtime Root Cause Report

**Status:** Historical seed-9501 generation failure and seed-9503 CARLA interruption are both documented. The six-method five-seed continuation subsequently completed at 90/90.

**Conclusions:** The seed-9501 generation shortfall was primarily caused by raw verifier/CARLA feedback contaminating later LLM prompts, with secondary enum and trace/timeout-handling defects. The separate seed-9503 failure occurred after a feasible candidate was accepted: CARLA's Unreal server crashed, causing streaming refusals and a downstream actor-cleanup timeout. The exact engine-level crash trigger remains unknown. Neither incident was caused by candidate selection.

## Reconstructed attempt sequence

`attempts.jsonl` contains eight durable attempt-start events, for attempt indices 0 through 7:

| Attempt | Result | Generation outcome |
|---:|---|---|
| 0 | `generation_failed` | Two schema rejections and four infeasible proposals |
| 1 | `completed` | Verifier-valid, simulator-completed, maneuver-completed; collision outcome |
| 2 | `generation_failed` | Five schema rejections and one configuration/schema rejection |
| 3 | `generation_failed` | Four schema rejections, one configuration/schema rejection, one Ollama timeout |
| 4 | `generation_failed` | Five schema rejections and one configuration/schema rejection |
| 5 | `generation_failed` | Two schema rejections, three Ollama timeouts, then generation deadline exceeded |
| 6 | `generation_failed` | Four schema rejections, one configuration/schema rejection, one Ollama timeout |
| 7 | Started; no result row | One incomplete/schema-invalid response is present; execution was externally stopped while this attempt was still in generation |

Thus there was one valid completion, six generation-failed attempts, and one unresolved started attempt. There is no `summary.json` for this interrupted run.

## Primary root cause: unbounded verifier feedback in the LLM prompt

After attempt 1, the runner passed `structured_feedback` and full verification history to `build_generation_prompt`. `src/g2v_v4_1/prompt.py` serialized both objects without projecting them to generation-relevant fields. Attempt 1's feedback included **155 collision-event records**; the serialized feedback was **40,828 characters**, including **39,672 characters** of collision-event data. The event payload contained CARLA actor IDs, timestamps, impulse vectors and other execution details.

The subsequent raw model responses contain structures matching that verifier telemetry, including `timestamp_run_relative_s`, `normal_impulse_world_n_s`, actor IDs, collision event objects, and analysis/error envelopes. The strict `CutInScenario` schema correctly rejected these as missing required scenario fields or forbidden extra fields. Across the six failed attempts, generation traces contain:

- 22 `scenario_schema_invalid` responses;
- 4 `scenario_configuration_invalid` responses;
- 4 `joint_kinematic_feasibility_failure` responses;
- 5 Ollama requests that timed out;
- 1 generation-deadline-exceeded event.

The traces persist response bodies and validation reasons, but the original implementation saved only a prompt hash, not the prompt text. Therefore the exact historical prompt size and model-token attribution cannot be reconstructed. The persisted feedback, source prompt construction, and response contents jointly establish the data-flow defect; the payload echo is strong evidence for the observed schema drift.

## Secondary contributing defects

1. **Prompt did not state the exact enum spelling.** The schema accepts only `scenario_type="cut_in"`. Observed responses used `CutIn` and `cut-in`; Pydantic rejected them. This occurred in attempt 0 and the successful attempt's rejected proposals.
2. **Timeouts were misclassified.** `OllamaTransportError` was categorized before checking its message for timeout, so all five timed-out calls appeared as `llm_transport_error`.
3. **Request-start events were absent.** Generation traces were appended only after a response or exception. A request still running when the process stopped had no durable request row, and `KeyboardInterrupt` left a started attempt without an `attempt_result` or partial summary.
4. **The bounded attempt was slow and silent until exit.** Up to three candidates with one retry each may make six synchronous LLM calls per attempt, bounded by the 360-second generation deadline. The prior process was manually stopped after a prolonged no-output wait; it was not a CARLA timeout.

## Excluded as the cause

- **CARLA handoff/simulator:** six failed attempts ended before candidate selection or simulator execution. Attempt 1 did complete CARLA and passed verification. No simulator exception is recorded in this run.
- **Candidate selection:** the six failed attempts had no feasible candidate set to select. No `selection_failed` event is recorded.
- **Scenario-ID generation:** accepted attempt-1 candidates used deterministic internal IDs; no ID collision or ID-related schema error is recorded.
- **Safety constraints:** feasibility rejections are genuine and correctly enforced; thresholds were not the source of the schema-shaped telemetry outputs.
- **LLM communication as the main cause:** five requests timed out, but most rejected responses were successfully received and failed strict schema/configuration checks. Timeout handling contributed to the shortfall, but does not explain the majority of failures.

## Minimal correction implemented

- V4.1 prompt version 2 sends only an allowlisted feedback/history projection to the model. Raw collision events, samples and CARLA telemetry are excluded; numeric verifier signals, maneuver status, scenario parameters and feedback outcome remain.
- The prompt gives the exact case-sensitive `scenario_type="cut_in"` and a schema-shaped example. Retry diagnostics now include categorical/configuration fields as well as numeric parameters.
- Each LLM request writes and fsyncs a `request_started` trace containing prompt, prompt hash/version and timeout before network I/O. Response/rejection records link to it by request ID.
- Interrupted requests receive an explicit trace event. A `KeyboardInterrupt` produces a durable interrupted attempt result and partial summary; it does not count as a completion.
- Ollama timeout errors are classified as `llm_timeout`, distinct from other transport failures.
- Safety thresholds, strict feasibility, selection weights, selection logic, and missing-value handling are unchanged.

## Reproduction and verification

Regression tests reproduce the observed `CutIn` versus `cut_in` rejection, construct 155 raw collision records and assert none enter the revised prompt, and simulate interruption during an Ollama request to verify durable request/attempt records.

A local non-evaluation Ollama smoke run returned an infeasible candidate on its first response (lane mismatch and computed gap `-6.666667 m`); the bounded retry used the diagnostic prompt and returned a schema-valid feasible candidate with computed gap `4.444444 m`. The infeasible proposal remained rejected. No simulation or evaluation seed was used for this smoke check.

The partial 9501 run remains immutable and is not resumed or combined with any new experiment.

## Fresh evaluation seed 9503: CARLA execution interruption

This incident is separate from the historical prompt-contamination failure above. The prompt repair worked far enough to obtain a feasible G2V candidate; the new failure occurred at the simulator stage.

### Observed sequence

1. Fresh run `g2v_v4_1_repair_seed_9503` durably recorded attempt 0 as `started`.
2. Its generation trace contains five rejected infeasible proposals followed by one `accepted_feasible` response. The accepted scenario passed the frozen strict gap rule; no safety threshold or validation was bypassed.
3. During CARLA execution, [`runtime_logs/g2v_v4_1_seed_9503.log`](results/FINAL_PAPER_EVIDENCE_V4_1/runtime_logs/g2v_v4_1_seed_9503.log) records repeated `streaming client: connection failed` messages with `actively refused` connections.
4. The same log records CARLA actor 252 destruction timing out after 60,000 ms. This is cleanup evidence after the simulator stopped responding; it does not identify why the stream connection was refused.
5. The attempt log contains the durable start event but no `attempt_result`; no CARLA-completed simulation, verifier result, or completion is counted for this attempt. Seed 9503's five baselines each completed 3/3 valid runs before the G2V attempt.

### Failure localization and limits

The evidence localizes the observed failure to CARLA client/server streaming during the simulator execution path in [`CarlaSimulator.run`](src/carla_sim/simulator.py), followed by an actor-destruction timeout in its `finally` cleanup. The candidate was generated and accepted; there is no evidence that Ollama communication, response parsing, scenario validation, feasibility checking, or candidate selection caused this incident.

The precise lower-level trigger is **unresolved**. The preserved log does not include a Python traceback identifying the failing `world.tick()` or sensor-stream call, and no corresponding CARLA server-side log was available. A later check showed CARLA 0.9.15 RPC reachable on Town10HD_Opt, ports 2000/2001 listening, and Ollama `llama3.1:8b` available. Those later checks do not prove that the streaming path was healthy during the failed attempt. They also do not justify retrying the evaluation.

The missing `attempt_result` means the execution did not reach the runner's normal result append. The durable start row and generation trace are preserved, but the available evidence cannot distinguish an external process interruption from a process/native failure that bypassed Python exception handling. It would be inaccurate to attribute this missing row to a specific V4.1 function defect.

### Correction and continuation outcome

The original start-only attempt was preserved and terminalized as interrupted with null measurements; it contributes zero valid completions. A minimal client cleanup correction was made in `src/carla_sim/simulator.py`: bounded cleanup RPC timeout, stop listeners before destroying actors, unique reverse-order actor destruction, and surfaced/logged cleanup failures. The append-only G2V runner preserves orphan starts and records interruptions without success-shaped fallbacks. Safety thresholds, feasibility rules, scoring weights, and candidate selection were not changed for this CARLA correction.

Four live Town10HD_Opt stability cycles completed 300 samples each with RPC/stream checks before and after. The existing experiment then continued only missing method/seed targets, preserving the original protocol and all prior raw evidence. The final package contains **90/90 valid completed simulations**, 30/30 method–seed cells at 3/3, and 90 unique valid scenario IDs. The 9503 interrupted start remains in the failure log and is not one of those 90. No result was fabricated.

The Unreal null-read trigger has not been proven fixed; the change mitigates bounded and safe client-side cleanup, and the original engine-level cause remains unresolved. Full live validation and evidence paths are in `results/FINAL_PAPER_EVIDENCE_V4_1/CARLA_RUNTIME_DIAGNOSIS_AND_VALIDATION.md`; final results and qualifications are in `results/FINAL_PAPER_EVIDENCE_V4_1/FINAL_EXPERIMENT_REPORT.md`.
