# Pilot 9111 Two-Fixes Implementation Report

## Summary

Implemented the two corrections identified in [PILOT_9111_FAILURE_ROOT_CAUSE_REPORT.md](./PILOT_9111_FAILURE_ROOT_CAUSE_REPORT.md). The six active methods, individual scenario bounds, 2 m threshold, safety metrics, selection weights, and experiment configuration are unchanged. No CARLA simulation, Ollama request, pilot, or experiment was run.

## Files changed

- [src/scenario/feasibility.py](./src/scenario/feasibility.py) — new shared `gap_at_cut_in > 2.0 m` feasibility rule and fixed three-proposal budget.
- [src/experiments/runner.py](./src/experiments/runner.py) — applies the common rule to all six methods before simulation; persists candidate parameters, predicted gap, decision, rejection reason, and method/attempt/candidate indices; preserves the method-specific selection and feedback paths; records full tracebacks in failed-attempt JSON.
- [src/scenario/llm_generator.py](./src/scenario/llm_generator.py) — retains raw scenario data when LLM validation rejects a proposal, allowing its available parameters and predicted gap to be logged.
- [src/carla_sim/vehicles.py](./src/carla_sim/vehicles.py) — reuses the shared gap calculation for defensive pre-spawn validation.
- [src/carla_sim/simulator.py](./src/carla_sim/simulator.py) — preserves unresolved target-lane IDs as null, records target-resolution and entry status, and prevents unresolved lanes from being reported as entered.
- [tests/test_joint_kinematic_feasibility.py](./tests/test_joint_kinematic_feasibility.py) — tests strict threshold cases, shared six-method filtering, bounded proposal collection/logging, and durable timeout failure records.
- [tests/test_simulator_instrumentation.py](./tests/test_simulator_instrumentation.py) — tests null target-lane identity, unresolved entry status, and retained collision/TTC/distance observations.
- [tests/test_attempt_failure_persistence.py](./tests/test_attempt_failure_persistence.py) — verifies traceback persistence in failure details.
- [tests/test_llm_generator.py](./tests/test_llm_generator.py) — verifies rejected LLM proposals retain their raw parameters and calculated gap.
- [tests/test_proposed_feedback_trace.py](./tests/test_proposed_feedback_trace.py) — verifies Proposed G2V feedback and that the five baselines do not receive G2V semantic feedback.
- [docs/g2v_improvements_and_pilot.md](./docs/g2v_improvements_and_pilot.md) — documents the common feasibility condition and proposal/fairness policy.

No configuration or result files were changed.

## Fix details

### Joint kinematic feasibility

All six methods now apply the same calculation before CARLA:

`gap_at_cut_in = initial_distance_m + ((npc_speed_kmh - ego_speed_kmh) / 3.6) * cut_in_time_s`

A candidate is feasible only when `gap_at_cut_in > 2.0`. Exactly 2.0 m and smaller values are rejected. The existing per-field bounds and other lane, route, collision, TTC, distance, and validity checks are unchanged. CARLA-side spawn validation uses the same shared helper as a defensive check.

Each outer method/seed attempt has a maximum of **three candidate proposals**, distinct from its CARLA attempt index. Proposal slots—including generation failures—are recorded; rejected candidates retain their available parameters, predicted gap, and explicit reason. Random, Search-only, Independent LLM, Scenic-inspired DSL, and ChatScene-inspired use the first feasible proposal in generation order. Proposed G2V ranks only feasible candidates using its existing selection procedure and unchanged weights. No feasible candidate means the attempt fails without CARLA; an accepted proposal can cause at most one CARLA simulation. The outer attempt ceiling is not increased.

### Nullable target lane and failures

When target waypoint resolution fails, target lane, road, and section identifiers remain null; `npc_target_lane_resolution_status` states whether resolution succeeded, the waypoint was unavailable, or the projection distance was invalid. `npc_target_lane_entry_status` reports `unresolved_target_lane` rather than a success state. No lane identity is fabricated. Existing collision, TTC, distance, and other safety observations remain independent and unchanged.

Future persisted attempt failures now include formatted Python traceback text alongside the failure category, type, and reason.

## Validation

- Full offline test suite: **187 passed** (`python -m pytest -q`).
- Python compilation: **passed** (`python -m compileall -q src scripts tests`).
- Targeted feasibility, LLM proposal, instrumentation, failure-persistence, and feedback tests: **36 passed**.
- The six-method runner tests verified infeasible candidates were recorded and not sent to the simulator; only the feasible proposal reached the test simulator.
- Generation-timeout test verified the attempt is persisted as `generation_timeout`, includes a traceback, and does not invoke the simulator.
- No live CARLA or Ollama integration was attempted.

## Preservation and backups

- The pre-edit backup is at `C:\Users\User\.copilot\session-state\de08677a-c19d-4d29-a448-0902214d725f\files\pilot9111-two-fixes-preedit`. It contains the source/config/test/script snapshot, the 2,467-file results checksum manifest, and a pre-edit copy of the documentation.
- Backup manifest SHA-256: `592fb5f5d879b8167b62888cb4542b51702c56d06910c451fe96f7374e0394f0`.
- Results-manifest SHA-256: `d538a559eda13af948dff0bae9a49d335d8f7131eed355aba3141a46beebf09d`.
- Recomputed results-tree comparison: **2,467 files before and after; 0 missing, 0 new, 0 changed**.
- `results/raw/g2v_spawn_pool_v2_9111/` remains present with its original **66 files**, included in the unchanged checksum comparison. It was not resumed or otherwise modified.
- Python-generated bytecode was restored to its pre-edit versions (and newly generated bytecode removed) after validation.

## Remaining limitations and recommended fresh pilot protocol

The shared feasibility calculation is the requested constant-speed prediction; it does not model acceleration or prove that CARLA will execute the maneuver. Conditioning proposals on this constraint changes the joint sampled distribution, even though all individual bounds remain unchanged. The four-pair pool and runtime actor-spawn success still require validation in a separately approved CARLA run.

Do not resume seed 9111 or reuse its experiment ID. Before collecting replacement pilot data, review and freeze the common three-proposal policy and a fresh seed/ID allocation. Because the prior report found the five-attempt/three-completion target unrealistic for some methods at the observed rates, first use an explicitly approved, separately identified calibration pilot to re-estimate feasibility and completion rates under the new constraint. Then preregister an attempt budget and replacement multi-seed plan based on those rates. No such configuration update or pilot launch was made here.
