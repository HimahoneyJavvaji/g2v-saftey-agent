# G2V-V4.1 Offline Implementation Report

## Status and scope

The approved V4.1 changes are implemented in a new `src/g2v_v4_1/` package with a separate development configuration. The implementation is isolated from V3 and V4. This work was offline only: no CARLA execution, Ollama request, pilot, or full experiment was run.

The implementation reuses the project’s read-only `CutInScenario` schema and shared cut-in feasibility equation. It does not import V4 modules or change shared V3/baseline code.

## New implementation files

- [`src/g2v_v4_1/__init__.py`](../../src/g2v_v4_1/__init__.py)
- [`src/g2v_v4_1/constants.py`](../../src/g2v_v4_1/constants.py)
- [`src/g2v_v4_1/config.py`](../../src/g2v_v4_1/config.py)
- [`src/g2v_v4_1/ids.py`](../../src/g2v_v4_1/ids.py)
- [`src/g2v_v4_1/validation.py`](../../src/g2v_v4_1/validation.py)
- [`src/g2v_v4_1/feedback.py`](../../src/g2v_v4_1/feedback.py)
- [`src/g2v_v4_1/diversity.py`](../../src/g2v_v4_1/diversity.py)
- [`src/g2v_v4_1/prompt.py`](../../src/g2v_v4_1/prompt.py)
- [`src/g2v_v4_1/client.py`](../../src/g2v_v4_1/client.py)
- [`src/g2v_v4_1/trace.py`](../../src/g2v_v4_1/trace.py)
- [`src/g2v_v4_1/generation.py`](../../src/g2v_v4_1/generation.py)
- [`src/g2v_v4_1/adaptation.py`](../../src/g2v_v4_1/adaptation.py)
- [`src/g2v_v4_1/selection.py`](../../src/g2v_v4_1/selection.py)
- [`src/g2v_v4_1/execution.py`](../../src/g2v_v4_1/execution.py)
- [`config/g2v_v4_1_development.yaml`](../../config/g2v_v4_1_development.yaml)
- [`tests/test_g2v_v4_1.py`](../../tests/test_g2v_v4_1.py)

The four requested audit/report deliverables are [`G2V_V4_1_CHANGELOG.md`](./G2V_V4_1_CHANGELOG.md), [`G2V_V4_1_TEST_REPORT.md`](./G2V_V4_1_TEST_REPORT.md), and [`G2V_V4_1_VALIDATION_AND_INTEGRITY_AUDIT.md`](./G2V_V4_1_VALIDATION_AND_INTEGRITY_AUDIT.md), along with this report.

## Architecture and data flow

1. `OllamaRawClient` is a V4.1-local transport adapter. It returns the model response text without parsing the scenario JSON so malformed output can be retained. No request was made in this task.
2. `G2Vv41Generator` builds a versioned prompt with the strict feasibility formula, inequality, full scenario bounds, and (on retry) the last rejection’s computed gap, exact reason, and available response parameters.
3. The parser removes only `scenario_id` from the returned object before validating. Scenario fields remain under the existing strict schema. The shared parameter validator applies bounds and the same strict `> 2.0 m` feasibility gate. The generator creates the accepted scenario ID from master seed, candidate index, retry index, and effective parameters.
4. Each model call produces a separate accepted/rejected trace row. The row contains prompt hash/version, config version, raw response when available, parsed candidate, validation category, exact reason, feasibility inputs, computed gap, and status. `GenerationTraceRecorder` creates a new JSONL path exclusively and appends response rows without overwriting an existing file.
5. `bounded_mutations` validates every mutation and labels rejected ones. `accepted_mutations` exposes only accepted fallback scenarios.
6. `select_candidate` revalidates proposals, applies the existing near-duplicate policy, scores only eligible candidates, records per-candidate evidence counts and neutral-region status, and validates the selected candidate again.
7. `execute_candidate` is the final simulator handoff boundary. It revalidates immediately before invoking the injected simulator and raises before that call for an infeasible candidate. It imports no CARLA module; tests use an in-memory fake simulator.

There is no V4.1 CARLA pilot runner in this offline revision. A future runner must wire the append-only recorder and use `execute_candidate` as its sole simulator handoff.

## Before/after behavior for the audited defects

| Defect | V4 behavior | V4.1 behavior |
|---|---|---|
| Maneuver execution conflated with safety feedback | Failed/incomplete cut-ins could receive `near_critical` or `too_safe`; feedback did not carry distinct maneuver completion. | Feedback carries `maneuver_status` (`completed`, `incomplete`, `failed`, `unknown`), nullable `maneuver_completed`, separate collision/TTC/distance event flags, and `feedback_outcome`. Collision and finite TTC below 1.0 s take priority even for failed maneuvers. An incomplete noncritical maneuver becomes `maneuver_incomplete`, not `too_safe` or a negative target-maneuver example. |
| Safety-pass field ignored center-distance violations | “Pass” could mean only no collision/TTC-critical failure, despite distance below 8.0 m. | Pass is false if collision, critical TTC, or center distance below 8.0 m is measured. It is true only when each criterion is known to pass and the simulation/verifier are complete/valid; otherwise it is `None`. Maneuver completion is kept separate. |
| Missing data could be misread as safe | Missing TTC or other measurements risked ordinary safe categorization. | Missing measurements remain `None`; unavailable measurements are not replaced with zero. Measured TTC, cut-in TTC, timestamps, center distance, collision details, callback count, and maximum closing speed are carried in feedback. |
| One-class history gave a misleading `C` value | One collision could make every candidate `C=1.0`; incomplete noncritical runs could count as negative. | `C=0.5` for empty/one-class evidence. Critical collision/TTC observations remain positive; negative labels require a valid completed target maneuver, explicit no collision, and finite noncritical TTC. Score traces include positive, negative, and effective labeled sample counts. `C` is a heuristic, not a calibrated probability. |
| Region component was saturated | Joint-cell region scores were usually 1.0 with sparse history. | `R=0.5` neutral under version `neutral_v1`, marked explicitly nondiscriminative. A future replacement has a versioned insertion point but no new coverage formula was selected. |
| Retry prompt omitted rejected proposal details | Retry repeated generic constraint wording without the computed gap/reason. | Prompt includes the exact equation and strict inequality initially; retry includes the previous computed gap, exact rejection reason, and relevant values present in the response. The rejected candidate is never silently repaired. |
| Rejected response evidence was incomplete | Rejected raw/parsed proposal content and exact feasibility inputs were not retained. | Per-response traces retain raw text, parsed candidate where parseable, candidate/retry index, prompt hash/version, config version, validation category, rejection reason, feasibility inputs/gap, and acceptance status. Separate counters distinguish calls, received responses, rejected response events, transport/request failures, and retry calls. |
| LLM-created scenario IDs caused schema rejections | Numeric/missing IDs could reject otherwise usable proposals even though V4 later replaced IDs. | The prompt no longer asks for `scenario_id`; the parser ignores that metadata key and retains strict validation for scenario fields. Accepted IDs are deterministic SHA-256 identifiers over seed/index/retry/parameters. |
| Validation gaps across pipeline stages | Individual paths needed consistent strict rechecking. | Generation, each mutation, selection eligibility, selected-candidate completion, and the immediate simulator handoff all invoke the same strict validator. |

## Frozen values

The configuration loader refuses changes to the following values:

- Feasibility: `gap_at_cut_in = initial_distance_m + ((npc_speed_kmh - ego_speed_kmh) / 3.6) * cut_in_time_s`, requiring **strictly greater than 2.0 m**.
- Critical TTC: **1.0 s**.
- Near-critical TTC: **2.0 s**.
- Minimum center distance: **8.0 m**, using verifier `min_distance_m`; bounding-box projection gap is not substituted.
- Selection weights: **0.35 C + 0.10 D + 0.10 R + 0.20 N + 0.15 F + 0.10 G**.
- Initial proposal/retry budget: **3 candidates and 1 retry per candidate**, unchanged from V4.
- Region score: **0.5**, neutral; novelty and batch-diversity calculations remain separate.

## Unresolved limitations and readiness

- The new package has no end-to-end CARLA runner. The final execution gate is tested with a fake simulator, but actual runner integration remains necessary before a pilot can be prepared.
- Durable generation traces require the future runner to provide `GenerationTraceRecorder` as the callback. Returned traces are also available in memory.
- The new local Ollama transport and error-retention path were tested only with mocked network responses; no model request or CARLA integration was run.
- Candidate criticality remains a sparse-history inverse-distance heuristic. No calibration or performance claim is made.
- `R` is intentionally nondiscriminative until a coverage metric is independently specified and evaluated.

The offline implementation is ready for an independent code/pilot-protocol review. It is **not** a claim of pilot readiness or a request to execute a pilot; runner integration and review must precede any separate experiment authorization.
