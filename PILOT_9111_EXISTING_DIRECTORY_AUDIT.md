# Pilot 9111 Existing Directory Audit

**Audit date:** 2026-11-26  
**Experiment ID:** `g2v_spawn_pool_v2_9111`  
**Scope:** Read-only inspection only. No file in the existing experiment directory was modified. No simulation or Ollama request was launched.

## Finding

`results/raw/g2v_spawn_pool_v2_9111` is an existing, partially executed experiment, not an empty directory or harmless initialization. It contains **13 valid completed CARLA simulation results**, **24 finalized attempt records**, and **one started but unfinished Proposed G2V attempt**. Do not rerun the original non-resume command or treat this seed as a clean pilot run.

No experiment runner process was found during the audit. CARLA and Ollama service processes were present, but neither was evidence of an active run for this experiment.

## Directory contents

The directory contains **66 files, 53,847,156 bytes**, organized as:

| Location | Files | Contents |
|---|---:|---|
| Experiment root | 30 | `metadata.json`, archived `config.yaml`, `spawn_pair_pool.json`, `attempts.csv`, `attempt_events.jsonl`, `results.csv`, five method-runtime JSON files, six method-memory JSONL files, and per-run result JSON files |
| `attempt_details/` | 25 | Per-attempt records, including details for the unfinished Proposed attempt |
| `failed_attempts/` | 11 | Per-attempt failure records |
| **Total** | **66** | Existing experiment evidence; preserved in place |

Other persisted files include the experiment's metadata, configuration snapshot, spawn-pool archive, summary/result CSV, append-only attempt events, method runtime/memory records, and individual successful/failed attempt JSONs.

## Attempts and completions

The event log contains **25 `started` events** and **24 `finished` events**. The attempt table has 24 terminal rows: **13 `completed`** and **11 `simulation_failed`**. There are **13 unique result rows**, all with `simulation_completed=true` and `valid=true`. Seven of those 13 report `cut_in_completed=true`; valid CARLA completion does not mean every cut-in maneuver completed.

| Method | Finalized attempts | Valid completed CARLA simulations | Attempt indices found |
|---|---:|---:|---|
| Random | 4 | 3 | 0–3 |
| Search-only | 3 | 3 | 0–2 |
| Independent LLM (`llm_only`) | 5 | 1 | 0–4 |
| Scenic-inspired (`scenic_dsl`) | 5 | 2 | 0–4 |
| ChatScene-inspired (`chatscene`) | 5 | 3 | 0–4 |
| Proposed G2V (`proposed`) | 2 finalized, 1 unfinished | 1 | 0–2 |
| **Total** | **24 finalized, 1 unfinished** | **13** | **25 started attempts** |

The 11 finalized failures are categorized in `attempts.csv` as:

- **9 `scenario_spawn_pair_infeasible`**: the recorded predicted gap at cut-in was insufficient; these attempts have no completed result row.
- **2 `carla_execution_failure`**: the recorded error was `'NoneType' object is not subscriptable`; these attempts have no completed result row.

The unfinished attempt is `proposed`, index **2**, run ID `g2v_spawn_pool_v2_9111-proposed-2`. Its event log has a `started` event and no matching `finished` event or attempt-table row. Its detail file remains `status: in_progress`, `stage: generation`; two candidates were validated and a third candidate was in progress. No result row exists for it. It is an interrupted generation attempt, not a completed simulation.

## Stored identity, configuration, and spawn-pool fingerprint

The archived metadata reports:

- Experiment ID: `g2v_spawn_pool_v2_9111`
- Master seed: `9111`
- Role: `pilot`
- Attempt ceiling: **5 per method per seed**
- Active methods: `random`, `search_only`, `llm_only`, `scenic_dsl`, `chatscene`, `proposed`
- Archived `Town10HD_Opt` pool ID: **`ebfd6786fd22c391`**, with a fingerprint present

The stored pool file wraps map-specific pool data under `pools.Town10HD_Opt`; that entry also has ID `ebfd6786fd22c391` and four pair IDs. The 13 result rows reference that same pool ID.

The archived `config.yaml` and current `config/pilot_g2v_spawn_pool_v2.yaml` match **both byte-for-byte and after YAML parsing**. The snapshot specifies seed `9111`, the same six methods, the five-attempt ceiling, and target of three completed runs. The experiment ID is stored in metadata rather than as an `experiment_id` setting in the YAML.

## Running-process check

At audit time there was **no Python process** and no command line matching `run_experiment.py` with this experiment ID. The CARLA and Ollama services were running, but no experiment request was made to either service during this audit.

## Resume-safety assessment

The runner's resume path checks the archived YAML against the loaded configuration, master seed, experiment role, attempt ceiling, and archived spawn-pool metadata. Its attempt-budget validation scans attempt rows, start/finish events, results, attempt details, and failed-attempt files for indices outside `0..4`. On resume, it recovers a started-but-unfinished attempt as interrupted, records it as terminal, and does not repeat already-terminal attempts. The runner also validates the current pool against the archived pool before scenario execution.

For this directory, the archived configuration matches the current YAML, the seed and pilot role are consistent, and the pool fingerprint is recorded. Thus the directory is **structurally eligible for a controlled resume** with this exact configuration; this audit did not invoke resume or verify the live pool by connecting to CARLA.

However, a resume **cannot complete the stated three-valid-completions target for every method within the existing five-attempt ceiling**:

- `llm_only` has used indices 0–4 and has one valid completion.
- `scenic_dsl` has used indices 0–4 and has two valid completions.
- The Proposed G2V attempt at index 2 will be recovered as terminal/interrupted; only indices 3 and 4 remain available.

Running all methods with `--resume` would not rerun terminal attempts, but it cannot repair the two exhausted method budgets. Therefore, do not treat a resume as a way to finish the six-method target. Preserve this directory as a partial pilot record and decide explicitly whether to (a) salvage only remaining Proposed attempts, accepting the method shortfalls, or (b) approve a separately identified replacement-seed plan. Do not silently restart this seed as if no work had occurred.

## Next command

**No command is justified to complete the six-method pilot under the current five-attempt limit.** Do not run the original command without `--resume`.

If the explicit decision is to salvage only the remaining Proposed G2V attempts, the controlled resume command would be:

```powershell
.\.venv\Scripts\python.exe scripts\run_experiment.py --method proposed --runs 5 --target-completed 3 --seed 9111 --experiment-id g2v_spawn_pool_v2_9111 --resume --config config\pilot_g2v_spawn_pool_v2.yaml --experiment-role pilot
```

That command is provided for review only and was **not run**. It would recover Proposed index 2 as interrupted and could execute only indices 3 and 4; it cannot produce the missing Independent LLM or Scenic-inspired completions. Approval and an explicit choice of recovery objective are required before running any command.
