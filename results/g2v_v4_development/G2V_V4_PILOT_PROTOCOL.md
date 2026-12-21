# G2V-V4 Controlled Pilot Protocol

## Purpose and limits

This is a small, single-method engineering pilot to verify the V4 end-to-end loop and identify regressions. It is not a six-method comparison and must not be compared to the full FINAL V3 cohort as if budgets, seed pairing, and uncertainty were equivalent. No superiority or improvement claim is permitted from this pilot.

**Execution status:** Preflight passed and the fixed nine-attempt actual pilot completed. See [`G2V_V4_PILOT_RESULTS.md`](./G2V_V4_PILOT_RESULTS.md) for measured outcomes and the stop decision. No full experiment was launched.

## Preconditions

1. Run the full offline test suite successfully in the Python 3.7.9 project environment.
2. Verify FINAL V3 integrity against [`integrity/final_v3_integrity_before.json`](./integrity/final_v3_integrity_before.json); do not copy, overwrite, or regenerate any frozen V3 result.
3. Ensure CARLA 0.9.15 is running and serves Town10HD_Opt with the configured Tesla Model 3/Audi TT blueprints.
4. Ensure Ollama is reachable and the exact `llama3.1:8b` model is installed.
5. Run the non-executing availability and model preflight:

```powershell
& .\.venv\Scripts\python.exe scripts\run_g2v_v4_pilot.py --preflight-only
```

If any prerequisite fails, stop. Do not generate synthetic, mocked, or substitute CARLA results.

## Frozen design

- Simulator and conditions: CARLA 0.9.15, Town10HD_Opt, fixed delta 0.05 s, Tesla Model 3 ego, Audi TT NPC; safety thresholds and scenario ranges match the preserved FINAL V3 configuration.
- LLM: local Ollama `llama3.1:8b`.
- Master seeds: 9401, 9402, 9403. These were checked as unused in existing raw attempt CSVs and are outside the FINAL V3 4301–4330 range and the separate failed 9101–9103 engineering pilot range.
- Budget: exactly three outer attempts per master seed (maximum nine attempts, maximum nine CARLA executions). There is no automatic top-up to reach a target number of valid completions.
- Candidate budget: maximum three LLM candidates per attempt; one retry per candidate; 360-second total candidate-batch deadline.
- Selection and adaptation: the formula, normalized components, thresholds, 0.005 normalized-L1 duplicate boundary, and weights are frozen in the separate V4 config and implementation report. No pilot-result tuning.
- Feasibility: configured bounds and the shared strict `gap_at_cut_in > 2.0 m` rule gate every generated/mutated/fallback/selected scenario and run immediately before CARLA.

## Execution and records

After preflight succeeds, the bounded actual pilot is explicitly launched with:

```powershell
& .\.venv\Scripts\python.exe scripts\run_g2v_v4_pilot.py --run
```

The runner creates a new, timestamped directory under `results/g2v_v4_pilot/`. It refuses to overwrite an existing directory. The copied config and metadata include the config hash and preflight result. `attempts.jsonl` is append-only during the run and flushes:

- Every attempt start and every LLM response/retry/rejection.
- Candidate score components, selected source, fallback records, and pre-CARLA feasibility result.
- Full raw CARLA sample logs, collision information, verifier result, structured feedback, and attempt status.
- Generation, simulation, incomplete, and invalid outcomes; no attempt is silently removed.

The runner writes `pilot_summary.json` with the V3-aligned critical discovery, collision, TTC, distance, safety violation, validity/completion, retry, redundancy, unique-scenario, normalized pairwise diversity, and parameter coverage metrics. A human-readable `G2V_V4_PILOT_RESULTS.md` is produced only after a real CARLA/Ollama pilot is completed and its raw records are inspected. If preflight fails, no pilot result report is produced.

## Evaluation and stop conditions

Report valid completions, simulator completions, generation failures, invalid/incomplete runs, collision outcomes, missing TTC status, verifier metrics, redundancy, measured diversity, and any fallback usage. Highlight regressions and data limitations. Do not imply statistical significance or compare small-pilot percentages to the full V3 set as a fair efficacy test.

Stop after the fixed budget. Do not automatically start a full experiment.

## Later fair final evaluation (only if pilot behavior is promising)

1. Freeze V4 source and config and create a separately reviewed protocol before selecting any holdout results.
2. Use a fresh, common seed set for all six methods: Random, Search-only, Independent LLM, Scenic-inspired DSL, ChatScene-inspired, and G2V-V4.
3. Apply identical CARLA build, map, vehicle, weather, traffic, safety metric definitions, simulation budgets, and per-seed attempt policies.
4. Preserve every attempt and missing observation; do not replace failed or invalid runs selectively.
5. Analyze paired seed-level outcomes, report effect sizes and confidence intervals, and apply Holm correction across the planned pairwise method comparisons.
6. Preserve immutable raw logs, configs, model/runtime metadata, and analysis outputs under a new experiment identifier. Claim superiority only if these prespecified analyses support it.

