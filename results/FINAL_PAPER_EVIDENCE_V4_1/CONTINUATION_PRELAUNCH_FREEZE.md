# V4.1 Evaluation Continuation: Prelaunch Freeze

**Status:** Frozen before continuing the incomplete 51/90 experiment. This addendum is authorized by the latest continuation instruction and supersedes only the earlier protocol's prohibition on resuming the partial run. It does not change the pre-registered methods, seeds, budgets, configuration, thresholds, or metrics.

## Preserved state and exact shortfall

The source experiment records were independently recounted before continuation:

- Seeds 9501 and 9502: all five baselines and G2V-V4.1 have 3/3 valid completed simulations.
- Seed 9503: each of the five baselines has 3/3; G2V-V4.1 has one durable start, no terminal result, and 0 valid completions.
- Preserved valid completions: 51 (45 baseline, 6 G2V-V4.1).
- Missing target: 39 (three G2V-V4.1 completions for seed 9503, plus 18 completions for each of seeds 9504 and 9505).

No existing attempt, result, trace, configuration, or historical report will be overwritten. Seed 9503 G2V-V4.1 will continue under `g2v_v4_1_repair_seed_9503` using the new guarded append-only resume path. Its start-only attempt will be terminalized as interrupted with null measurements before a new attempt index is allocated. The already registered IDs for seeds 9504–9505 remain:

| Seed | Baseline ID | G2V-V4.1 ID |
|---:|---|---|
| 9504 | `final_v41_repair_seed_9504` | `g2v_v4_1_repair_seed_9504` |
| 9505 | `final_v41_repair_seed_9505` | `g2v_v4_1_repair_seed_9505` |

Each method/seed cell retains the original target of three valid completed simulations and a maximum of 12 outer attempts. Under the frozen protocol, a valid completion is a CARLA-completed run with a valid verifier result; maneuver completion is reported separately. An incomplete maneuver may therefore be a valid completed simulation, but must never be described as a completed safe maneuver. Generation failures, rejected proposals, invalid verifier results, simulator failures, and interruptions do not count as valid completions.

## Exact comparison set

The baseline runner's `--method all` includes a legacy `proposed` implementation. It will not be used. The baseline invocation will explicitly run only:

1. `random`
2. `search_only`
3. `llm_only`
4. `scenic_dsl`
5. `chatscene`

The sixth and only proposed method is the isolated G2V-V4.1 runner. FGBM and the legacy `proposed` implementation are excluded.

## Frozen environment and configuration

- CARLA server and API: 0.9.15.
- Map: `Town10HD_Opt`.
- Ego/NPC, weather, duration, fixed delta, safety thresholds, feasibility rule, and measurement definitions: unchanged from `FINAL_EXPERIMENT_PROTOCOL.md`.
- Baseline configuration SHA-256: `a7d727da3a741c0578886c7d9c10323ed21503daa9f01ca9876c574ff3168010`.
- G2V-V4.1 configuration SHA-256: `005ebe87b052b3dee05d5dea1aa6f147cad2c66d13ce71e7f894dc2f78f6d9a0`.
- The baseline review configuration matches the seed-9503 source snapshot byte-for-byte. The G2V configuration matches the seed-9503 snapshot byte-for-byte.
- CARLA 0.9.15 and Town10HD_Opt were live-verified. Three repeated spawn/execute/cleanup cycles and one post-cleanup-fix cycle completed; each collected 300 samples, restored asynchronous settings, retained the configured map, left no dynamic actors, and had RPC and streaming listeners available. Active TCP peers to streaming port 2001 were observed during a cycle.
- Ollama returned HTTP 200 for `llama3.1:8b` and completed a separate health generation with `OK`.
- C: had approximately 479 GB free at prelaunch.

The diagnostic wrong-config smoke invocation and its recovery are excluded from the experiment and are documented in `CARLA_RUNTIME_DIAGNOSIS_AND_VALIDATION.md`.

## Code and test freeze

The only code changes for continuation are CARLA cleanup lifecycle hardening and append-only recovery of a durable start-only G2V attempt. G2V scoring, candidate selection, prompts, thresholds, feasibility, method definitions, and metrics are unchanged. The full offline suite passed: **266 passed**.

SHA-256 values at freeze:

| File | SHA-256 |
|---|---|
| `src/carla_sim/simulator.py` | `b67dee868ce7453afe328ac150e9d43645ddf920dd7f2fa0dc7f93d9b7f7f400` |
| `src/g2v_v4_1/runner.py` | `3935f8101a7abfea6622b9bc1525b4f6d2c60aaa4839c041ae958bc8e3145b77` |
| `scripts/run_g2v_v4_1.py` | `471c2f8e3079589e576efe1f271e89649a9700d1169a132d87bef991868c673d` |
| `tests/test_carla_actor_cleanup.py` | `d7b4c3825bb7502c9934ec1a990624988837042a0b7ae3416e01223ca88e3ad7` |
| `tests/test_g2v_v4_1_runner.py` | `785734a34e2ec3c9b5bc62ad56495991b1850af659cc606586c14e783f130acb` |
| `tests/test_strict_pilot_enforcement.py` | `b2166a856800eb53569d129902e5a09d7b4133967ac443dec4b093d03a7ed7b1` |
| `results/FINAL_PAPER_EVIDENCE_V4_1/configurations/baseline_review_config.yaml` | `a7d727da3a741c0578886c7d9c10323ed21503daa9f01ca9876c574ff3168010` |
| `config/g2v_v4_1_development.yaml` | `005ebe87b052b3dee05d5dea1aa6f147cad2c66d13ce71e7f894dc2f78f6d9a0` |

This addendum is a continuation record, not a replacement for the frozen original protocol or the preserved 51-completion checkpoint.
