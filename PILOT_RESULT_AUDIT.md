# Pilot Result Audit

Audit date: 2026-10-30

## Scope and evidence

This audit inspects the existing pilot experiment `20261030T052328Z`, its `results.csv`, `attempts.csv`, scenario JSON files, saved `config.yaml` and `metadata.json`, processed summary/statistical CSVs, and generated figures. It also records the status of the later, separate `20261030T052555Z` batch without treating it as a completed comparison. No raw pilot results were changed.

## Findings

| Check | Finding |
|---|---|
| Five methods executed | Yes. `random`, `search_only`, `llm_only`, `proposed`, and `fgbm` each have one result row and one `completed` attempt row in the pilot. |
| CARLA simulation completed | All five pilot rows have `simulation_completed=True` and `valid=True`. The execution path calls the real CARLA client/simulator and has no simulation fallback. Environment validation reported CARLA 0.9.15 and the live client successfully ran. These are credible CARLA-backed records; however, per-tick sample traces are not retained, so the raw measurements cannot be independently recomputed from the experiment directory alone. |
| Common settings | The saved pilot config specifies Town01, the Tesla Model 3 ego and Audi TT NPC, common scenario bounds, timestep, and safety thresholds. The saved metadata identifies the CARLA Python API as 0.9.15. All methods use the same simulator and verifier path. |
| Scenario ID uniqueness | Failed globally: `cut_in_001` occurs for `llm_only`, `proposed`, and `fgbm`. Result `run_id`s are distinct. IDs supplied by an LLM are currently accepted unchanged, so the ID field is not a reliable unique key. |
| Failure logging | The pilot's five attempts are all recorded as completed. A separate earlier experiment (`20261030T051250Z`) recorded a failed random attempt. The runner persists completed attempt rows immediately, but a process interruption during generation is not recorded because there is no attempt-start/in-progress record or interruption handler. |
| Invalid vs. completed | The five pilot rows are valid and completed, so the pilot itself has no invalid cases. The CSV schema has separate `valid` and `simulation_completed` fields. The analyzer currently counts every row in `results.csv` as a completed simulation without checking `simulation_completed`; this can miscount future incomplete verification rows. |
| Metric consistency | Safety results are produced through one `verify_samples` function with the same configured thresholds for all methods. The summary uses a common code path. However, the current summary uses the current config file instead of the experiment's saved config and computes safety rates on valid rows only. Denominators therefore need explicit definitions in the final analysis. |
| Summary vs. source rows | For the pilot, method row counts and validity/completion counts in `summary_metrics.csv` agree with the five source rows. Critical and collision counts also agree. Four of five rows have missing `min_ttc_s`; means over TTC are therefore not comparable for most methods. The summary's non-finite TTC values are blank in CSV, not zero. |
| Statistical suitability | Not suitable for superiority claims. There is one scenario per method. The stored statistical table compares only `min_ttc_s`; it reports `exploratory_insufficient_sample` for all method pairs, with no calculable p-values. With only one sample per method and four missing TTC values, no inferential conclusion is supported. |

## Pilot values from scenario-level rows

These are descriptive pilot observations only; `n=1` per method.

| Method | Completed | Valid | Critical | Collision | Min TTC (s) | Min distance (m) | Scenario ID |
|---|---:|---:|---:|---:|---:|---:|---|
| random | 1 | 1 | 0 | 0 | Missing | 11.0802 | `51a85865-d2da-43fc-a299-4246f1abe053` |
| search_only | 1 | 1 | 0 | 0 | Missing | 11.0451 | `a256a5a5-b613-4d10-93c9-8214223262c7` |
| llm_only | 1 | 1 | 1 | 1 | Missing | 3.3712 | `cut_in_001` |
| proposed | 1 | 1 | 0 | 0 | 15.6413 | 8.6000 | `cut_in_001` |
| fgbm | 1 | 1 | 1 | 1 | Missing | 3.3410 | `cut_in_001` |

The pilot is a smoke test only. Its collision and critical-scenario rates are descriptive, not evidence that any method is better.

## Separate partial batch

`20261030T052555Z` is not part of the one-run pilot and was not complete when inspected. Its durable files contain 41 completed simulations and matching completed attempt rows: random 10, search_only 10, llm_only 10, proposed 10, and fgbm 1. The process ended with `KeyboardInterrupt` while requesting a later FGBM candidate from Ollama. The interrupted request has no attempt-start/failure row. The batch also contains repeated LLM-provided scenario IDs, including repetitions within `llm_only`. These data must remain preserved and must not be presented as a completed 10-per-method comparison.

## Analysis defects to address before the main evaluation

1. Generate a unique canonical `scenario_id` in the runner after parsing each candidate, while retaining any LLM-provided identifier separately if useful.
2. Define completed simulations from `simulation_completed=True`, and report invalid, incomplete, generation-failed, and simulation-failed counts separately.
3. Persist an attempt-start record before generation and finalize it on success/failure; on resume, detect unfinished attempts without silently counting or duplicating them.
4. Load the frozen experiment config from the run directory for analysis instead of the current working config.
5. Calculate and report metric-specific denominators. Do not silently drop valid completed rows from completion/validity counts; for safety outcomes explicitly distinguish all completed runs from valid completed runs.
6. Persist raw per-tick CARLA sample measurements (or a trace file keyed by `run_id`) so reported TTC, distance, and collision classifications can be independently audited.
7. Use seed-aware analysis for the final study and mark low-sample comparisons exploratory. The existing Mann-Whitney/independent bootstrap approach does not model scenarios clustered within a seed/batch.
8. The existing plots are PNG-only and omit confidence intervals; the final graphs should be generated from frozen raw data with declared uncertainty intervals and PDF exports.

## Audit conclusion

The pilot demonstrates that all five method paths can complete a real CARLA simulation under the saved configuration. It does not demonstrate comparative effectiveness. The distinct run IDs make the rows traceable, but non-unique scenario IDs, missing TTC measurements, lack of persisted simulation traces, and the one-sample design limit auditability and inference. The 41-row later batch is a preserved partial run, not a finished evaluation.
