# G2V Post-Selection Correction and Holdout Stop Report

**Date:** 2026-11-26

## 1. Holdout stop and partial-state inventory

The 30-seed holdout batch was stopped after preservation. No holdout directory was deleted or reset.

| Holdout seed | Directory state | Attempt rows | Result rows | Final observed state |
|---|---|---:|---:|---|
| 4201 | Complete under the stopped batch | 23 | 18 | All six methods recorded terminal attempts; no remaining process |
| 4202 | Complete under the stopped batch | 21 | 18 | All six methods recorded terminal attempts |
| 4203 | Complete under the stopped batch | 23 | 17 | All six methods recorded terminal attempts |
| 4204 | Complete under the stopped batch | 19 | 18 | All six methods recorded terminal attempts |
| 4205 | Complete under the stopped batch | 20 | 18 | All six methods recorded terminal attempts |
| 4206 | Complete under the stopped batch | 21 | 17 | All six methods recorded terminal attempts |
| 4207 | Complete under the stopped batch | 19 | 18 | All six methods recorded terminal attempts |
| 4208 | Partial | 12 | 11 | Random, Search-only, Independent LLM, and Scenic attempt 0–2 state are recorded; stop occurred before Scenic completed the active attempt sequence and before later methods. |

Seeds 4209–4230 were not started. No holdout is resumed or reused.

## 2. Genuine G2V defect and correction

The V1/V2 runner could rank a deterministic mutation or bounded-fallback candidate produced outside the shared three-proposal batch. A runner-level gate prevented the final V2 scenario in the later implementation, but selection helpers could still choose an infeasible candidate if invoked directly or through a mutation/fallback branch.

The correction now:

- filters normal G2V LLM candidates by `_candidate_is_config_valid`, which includes the shared joint feasibility rule;
- validates direct LLM, mutation, and bounded-fallback selections;
- resamples mutation and bounded-fallback candidates for the proposal budget;
- adds joint-feasible resamples that adjust the target field and can increase initial gap, NPC speed, or reduce cut-in time;
- raises instead of retaining an infeasible candidate if no feasible candidate or resample exists;
- applies one generic strict pre-simulation feasibility gate to all six methods before `simulator.run()`;
- retains separate rejection/selection traces and never converts a proposal into a CARLA attempt.

The strict expression is:

`initial_distance_m + ((npc_speed_kmh - ego_speed_kmh) / 3.6) * cut_in_time_s > 2.0`

## 3. G2V path audit

| Path | Behavior |
|---|---|
| Normal candidate batch | Candidate list is filtered to feasible/config-valid proposals before ranking. |
| Initial batch selection | Initial ranking rejects a batch with no feasible candidate. |
| Feedback batch selection | Feasible LLM candidates are ranked only if eligible; infeasible LLM candidates are omitted. |
| Mutated feedback candidate | Mutation is retained only after feasibility and config validation. |
| Mutation retry/resampling | Mutate up to the configured candidate limit, then bounded joint-feasible resampling. |
| Bounded fallback batch | Every fallback candidate passes `_candidate_is_config_valid`; infeasible fallback candidates cannot enter the ranked pool. |
| No feasible fallback | Raises `ValueError` or `CandidateGenerationError`; it does not send a CARLA scenario. |
| Selected G2V candidate | Rechecked immediately before CARLA by the generic runner gate. |

## 4. Six-method pre-simulation audit

All six methods pass through the same runner gate after generation and before the CARLA call:

- Random
- Search-only
- Independent LLM
- Scenic-inspired DSL
- ChatScene-inspired
- Proposed G2V

The existing LLM/Scenic/ChatScene proposal traces and G2V feedback separation remain unchanged. Only the selected scenario is changed if a genuine G2V fallback defect is corrected.

## 5. Validation

- Full offline suite: 191 tests passed.
- Python compilation: `src`, `scripts`, and `tests` compiled successfully.
- Focused G2V and feasibility suite: 44 tests passed.
- Added regressions cover normal mutation, bounded fallback, infeasible retry/resampling, infeasible batch candidates, and shared pre-simulation selection.

## 6. Historical checksum and 9111

The pre-edit manifest was checked independently against the existing result tree.

- 2467 manifest entries checked.
- 0 missing historical manifest entries.
- 1 manifest entry differs: `results/experiment_log.md`.
- Difference reason: holdout runs appended holdout experiment-log entries to the historical root log after the exact pre-edit snapshot.
- Seed 9111: 66 files remain.
- No seed 9111 result was modified or resumed.

This report does not modify or rewrite the historical log to force a checksum match. The holdout log entries and pilot files are preserved as executed evidence.

## 7. Frozen implementation

A fresh V3 snapshot is created after the correction:

- Snapshot: `backups/g2v_post_selection_correction_v3_20261126T131015Z`
- Config SHA-256: `4960D3B9248BAEBDD94EB6D418F4F56B83FDFAFCDFC8CE895D305417D99BC808`
- Feedback generator SHA-256: `B02F1F40A2A13C81222770FF838C67C3059CF772F7739000807BC767DC8C3D27`
- Runner SHA-256: `B577834E81F4DF0784CA2FB98E9155C37D6CA45CCA0D2F6F4E89A1AAD1C0EF4D`

The pilot seed-role range is updated to include three clean calibration seeds 9115–9117.

## 8. Three calibration pilots

Prepared IDs, with no existing directory:

- Seed 9115 — `g2v_joint_feas_calibration_9115_v1`
- Seed 9116 — `g2v_joint_feas_calibration_9116_v1`
- Seed 9117 — `g2v_joint_feas_calibration_9117_v1`

Calibration policy remains: all six methods, five outer attempts, three valid targets, three proposals, Town10HD_Opt, pool `ebfd6786fd22c391`, and strict gap rule.

No calibration, holdout, or other experiment is launched by this report.
