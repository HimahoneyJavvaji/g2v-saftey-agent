# G2V-V4.1 Runner Implementation Report

## Result

Implemented an isolated V4.1 orchestration runner. It connects generation,
feedback, candidate selection, feasibility validation, CARLA execution, and
safety verification without changing V3, V4, the baselines, or historical
experiment evidence.

## Files created and modified

Created:

- `src/g2v_v4_1/runner.py` — experiment orchestration and append-only result
  persistence.
- `scripts/run_g2v_v4_1.py` — dedicated CLI; refuses network/simulator access
  unless `--run` is supplied.
- `tests/test_g2v_v4_1_runner.py` — offline fake-Ollama/fake-CARLA integration
  tests.
- `results/g2v_v4_development/G2V_V4_1_RUNNER_IMPLEMENTATION_REPORT.md`
- `results/g2v_v4_development/G2V_V4_1_RUNNER_TEST_REPORT.md`
- `results/g2v_v4_development/G2V_V4_1_RUNNER_INTEGRITY_AUDIT.md`

Modified:

- `src/g2v_v4_1/__init__.py` — exports `G2Vv41ExperimentRunner`.
- `src/g2v_v4_1/trace.py` — flushes and `fsync`s every append-only JSONL
  generation record.

No V3 or existing V4 file was modified.

## Integrated data flow

For each attempt, the runner:

1. Records the feedback and history supplied to generation.
2. Calls the V4.1 generator and connects its per-response callback to a unique
   `GenerationTraceRecorder` JSONL trace. Rejected and accepted responses,
   prompt/config versions and hashes, validation reasons, and retry indices
   remain separate records.
3. Ranks feasible candidates using the existing selector. If there are no
   novel feasible candidates, it may use only the existing bounded mutation
   path; mutation attempts and rejection reasons are included in the attempt
   log.
4. Revalidates the selected candidate, then uses
   `execute_candidate` as the **only simulator handoff**. That function
   revalidates immediately before invoking the simulator.
5. Persists the raw simulation result and samples, passes them to
   `verify_samples`, builds structured feedback, and supplies that feedback and
   the measured history to the next generation cycle.

There is no direct CARLA call in the runner. The CLI imports the existing
`CarlaSimulator` only after explicit `--run`; the runner calls only
`execute_candidate`.

## Persistence and failure handling

Each experiment receives a unique directory. It contains an exact configuration
snapshot and SHA-256, metadata with experiment ID and master seed,
`attempts.jsonl`, per-attempt generation trace files, and a summary. JSONL
records are flushed and synchronized to disk after each append. Existing
experiment IDs and trace paths are refused; files are never overwritten.

Generation failures and rejected responses are recorded without converting
them into successful scenarios. Simulator failures, verification failures,
selection failures, and execution-gate rejections have distinct result
statuses. A run does not support resume: restarting with an existing
experiment ID fails, preserving the partial evidence for inspection. Use a
new ID for a separately recorded run.

Missing measurements remain JSON `null`; they are not replaced with zero.
Bounding-box clearance is retained separately and is not used as a substitute
for center distance. Simulation completion and target-maneuver outcome are
separate fields; a completed simulation with an incomplete or failed maneuver
is recorded as `simulation_completed_maneuver_incomplete`.

## Unchanged constraints

- Joint feasibility: existing V4 equation and strict `gap_at_cut_in > 2.0 m`.
- Critical TTC: `1.0 s`.
- Near-critical TTC: `2.0 s`.
- Minimum center distance: `8.0 m`.
- Selection weights: `C=0.35`, `D=0.10`, `R=0.10`, `N=0.20`,
  `F=0.15`, `G=0.10`.

No thresholds, weights, or candidate-ranking behavior were tuned.

## Remaining limitations

- No real CARLA or Ollama session was run, so external connectivity, simulator
  behavior, and live-model response handling remain unverified.
- The runner deliberately has no resume/recovery mode; interrupted evidence is
  preserved, but continuation requires a new experiment ID.
- This implementation is not a pilot result and makes no performance claim.
  Any actual pilot requires separate review and authorization.
