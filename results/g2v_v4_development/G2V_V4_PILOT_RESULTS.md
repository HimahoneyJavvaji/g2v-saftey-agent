# G2V-V4 Actual Pilot Results

## Executive assessment

The bounded pilot produced a mixed engineering result and is **not sufficiently promising to freeze G2V-V4 or launch the full six-method experiment**.

Operationally, the closed loop ran end to end on actual CARLA and Ollama: all nine planned attempts produced valid completed simulations, the runner recorded 300 CARLA samples per attempt, no generation or simulator attempt failed, all nine parameter vectors were unique, and no within-seed duplicate was reported.

Safety outcomes are a material concern: **3/9 runs collided**, **5/9 met the V3-aligned safety-violation definition**, while **0/9 had finite TTC below the 1.0 s critical-TTC threshold**. The collision-driven primary critical-discovery rate is 33.3%, but this small, single-method pilot does not establish efficacy, and a collision count is not evidence that the generator found useful non-collision critical scenarios. Minimum-distance violations and the high retry rate warrant investigation before any final freeze. Do not start a full experiment based on these results.

These are descriptive pilot observations only. They are not a fair comparison with the full FINAL V3 data and do not support a superiority or improvement claim.

## Actual run

- Runtime: project Python 3.7.9 environment.
- Simulator: actual CARLA 0.9.15, Town10HD_Opt, configured Tesla Model 3 ego and Audi TT NPC.
- LLM: actual local Ollama `llama3.1:8b`.
- Master seeds: 9401, 9402, 9403; three attempts each; nine planned and nine recorded.
- Preflight: CARLA RPC, requested town, Ollama endpoint, and required model were available.
- All nine selected scenarios passed the configured-bounds and immediate strict `gap_at_cut_in > 2.0 m` check. The audit independently recomputed all nine selected scenario gaps.
- Raw samples: 300 per attempt, preserved in the per-attempt entries in [`attempts.jsonl`](../g2v_v4_pilot/g2v_v4_pilot_20261127T024932Z/attempts.jsonl).
- Frozen config copy and hash are in [`config.yaml`](../g2v_v4_pilot/g2v_v4_pilot_20261127T024932Z/config.yaml) and [`metadata.json`](../g2v_v4_pilot/g2v_v4_pilot_20261127T024932Z/metadata.json).
- The raw JSONL log is 18,302,551 bytes; SHA-256: `398ac66dd3fdabf30c7e97c627fff204c50aec2a1b5cbb36d7f15c7e38156279`.
- Config SHA-256: `c79a1c2dc4b290c7eae76c8aea971515eb63d570d1a39a4e37d28935df846d73`. Summary SHA-256: `bde8ca2ec8e9ecafe9949193c2c61c6569d4452f48adef9800f6db8f019782ee`.

## Aggregate metrics

The same primary critical-scenario, collision, TTC, distance, safety-violation, redundancy, normalized pairwise-distance, and parameter-coverage definitions used for V3 were applied. Rates use valid completed simulations except completion/reliability rates, which retain the full attempt denominator.

| Metric | Pilot result |
|---|---:|
| Planned / recorded attempts | 9 / 9 |
| Valid completed simulations | 9 / 9 (100.0%) |
| CARLA-completed simulations | 9 / 9 (100.0%) |
| Generation failures | 0 |
| Simulation failures | 0 |
| Invalid completed simulations | 0 |
| Primary critical-scenario count / rate (collision or TTC < 1.0 s) | 3 / 33.3% |
| Collision count / rate | 3 / 33.3% |
| Finite TTC < 1.0 s count / rate | 0 / 0.0% |
| Near-critical rate | 22.2% |
| Minimum-distance violations (< 8.0 m) | 5 / 9 (55.6%) |
| Safety violations (collision or TTC < 1.0 s or distance < 8.0 m) | 5 / 9 (55.6%) |
| Mean minimum TTC | 2.691 s (9 finite observations) |
| Mean minimum cut-in TTC | 2.337 s (6 finite observations) |
| Mean minimum distance | 10.317 m |
| Mean bounding-box clearance | 0.0149 m |
| Cut-in completed | 6 / 9 (66.7%) |
| Duplicate/redundancy rate | 0.0% |
| Unique effective parameter vectors | 9 |
| Mean pairwise normalized L1 distance | 0.2028 |
| Mean parameter-space range coverage | 50.8% |
| Attempts with at least one generation retry | 7 / 9 (77.8%) |
| Rejected proposals before selection | 19 total: 16 joint-feasibility, 3 schema/configuration |
| Bounded fallback selection | 0 / 9 |

The detailed machine-readable metrics are in [`pilot_summary.json`](../g2v_v4_pilot/g2v_v4_pilot_20261127T024932Z/pilot_summary.json).

The post-pilot integrity verification confirms that all 2,213 inventoried FINAL V3 evidence files still match their pre-development SHA-256 and length values; all 109 source files in the preserved V3 backup match the live files, and the backup manifest and listed contents verify. See [`final_v3_integrity_after_pilot_verification.json`](./integrity/final_v3_integrity_after_pilot_verification.json) and [`final_v3_source_integrity_verification.json`](./integrity/final_v3_source_integrity_verification.json).

## Per-seed observations

| Master seed | Valid completions | Collisions | Distance violations | Cut-in completed |
|---:|---:|---:|---:|---:|
| 9401 | 3/3 | 1 | 3 | 3/3 |
| 9402 | 3/3 | 1 | 1 | 2/3 |
| 9403 | 3/3 | 1 | 1 | 1/3 |

All three collisions had finite reported TTC above 1.0 s (approximately 1.04–1.10 s); they enter the primary critical-scenario count through the collision criterion, not through TTC below the frozen critical cutoff.

## Regressions and interpretation

- The 33.3% observed collision rate and 55.6% observed safety-violation rate are the main adverse signals. These rates are unstable with only nine attempts and are not compared statistically to FINAL V3.
- There were no finite TTC observations below 1.0 s, despite the collision events. This distinction matters: the primary metric counts collisions, but the pilot did not demonstrate finite-TTC critical discovery.
- A 77.8% retry rate and 16 rejected infeasible proposals show the generation/feasibility pressure remains substantial. Three schema/configuration rejections were also logged. No failed attempt was silently treated as a successful scenario.
- Execution reliability, uniqueness, and measured parameter diversity were positive operational observations, not evidence of improved safety discovery.
- Zero fallback usage means the pilot did not exercise the fallback branch in a real CARLA run; fallback correctness is supported by unit tests only.

The pilot does not establish why collisions or low measured distances occurred. The raw CARLA traces and parameter records should be reviewed before changing any thresholds or weights. Do not tune against these nine outcomes and then present the same pilot as independent evidence.

## Decision

**Do not freeze this V4 build for a final six-method comparison yet. Do not launch the full experiment.** Review the raw traces and the feasibility-rejection/LLM retry burden, define any follow-up changes as a new development revision, and repeat offline tests plus a separately seeded pilot before considering the conditional fair-evaluation plan in [`G2V_V4_PILOT_PROTOCOL.md`](./G2V_V4_PILOT_PROTOCOL.md).
