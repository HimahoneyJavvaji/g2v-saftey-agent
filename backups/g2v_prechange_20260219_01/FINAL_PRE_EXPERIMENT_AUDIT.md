# Final pre-experiment audit — six-method CARLA comparison

**Audit time:** 2026-11-23 12:33:33 +05:30  
**Decision:** Review candidate is prepared; the 300-simulation experiment has **not** been launched. Wait for explicit approval before running any launch command.

## Configuration validation

The archival root `FINAL_EXPERIMENT_CONFIG.json` names Town01, while the default `config/config.yaml` names Town05_Opt. Both files were left unchanged and must not be used for this proposed campaign. The new review files are:

- Runner YAML: `results/validation/carla_smoke_20261123T064443Z/full_experiment_config_review.yaml`
- Analysis protocol: `results/validation/carla_smoke_20261123T064443Z/six_method_protocol_review.json`
- Review summary: `results/validation/carla_smoke_20261123T064443Z/full_experiment_config_review.json`

The analysis command now supports `--protocol`; the new-run analysis must explicitly pass the review protocol so that it does not compare the Town10HD_Opt YAML against the archival Town01 configuration. The selected YAML was checked against the protocol by `validate_yaml_matches_protocol`. Its SHA-256 is `a7d727da3a741c0578886c7d9c10323ed21503daa9f01ca9876c574ff3168010`, matching the value recorded in both review files. The active method list is exactly the six methods below; FGBM is not listed.

| Setting | Reviewed value |
|---|---|
| Scenario family | Cut-in |
| Map | `Town10HD_Opt` |
| Seeds | 4101, 4102, 4103, 4104, 4105 |
| Valid completed target | 10 per method per seed |
| Attempt ceiling | 12 per method per seed |
| Target total | 300 valid completed CARLA simulations |
| Duration / timestep | 15 seconds / 0.05 seconds |
| Safety thresholds | TTC 1.0 s critical, TTC 2.0 s near-critical, distance 8.0 m, lateral TTC corridor 2.5 m, high closing speed 5.0 m/s |
| Output root | `results/raw` |
| Experiment IDs | `six_method_town10hd_seed_4101` through `six_method_town10hd_seed_4105` |

All five proposed output directories were absent at audit time, and the IDs are distinct from the existing `final_seed_4101`–`final_seed_4105` directories. The existing raw results and historical configurations have not been modified.

## CARLA map and live environment

The CARLA client connected to `127.0.0.1:2000`. Both client and server reported version 0.9.15. The active map was `Carla/Maps/Town10HD_Opt`, with 155 available spawn points. This agrees with the proposed runner YAML. `CarlaSimulator.run()` compares the live map to the configured map and calls `client.load_world(requested_town)` when they differ. Every proposed seed uses the same explicit review YAML, so the campaign is configured for one map; do not alter the map or YAML during a run or resume.

The pre-existing smoke validation also confirmed the Tesla Model 3 and Audi TT blueprints on this map.

## Six-method smoke results

The repeated six-method batch completed 7/7 valid CARLA simulations: one each for the first five methods and two for Proposed G2V. Including the earlier batch and the additional Search-only follow-up, the totals are:

| Method | Repeated batch | All smoke attempts | Valid CARLA completions | Generation/validation failures | CARLA execution failures |
|---|---:|---:|---:|---:|---:|
| Random | 1/1 | 2 | 2 | 0 | 0 |
| Search-only | 1/1 | 4 | 4 | 0 | 0 |
| Independent LLM | 1/1 | 2 | 2 | 0 | 0 |
| LLM + Scenic-inspired DSL | 1/1 | 2 | 2 | 0 | 0 |
| ChatScene-inspired knowledge-enabled | 1/1 | 2 | 2 | 0 | 0 |
| Proposed G2V | 2/2 | 4 | 3 | 1 | 0 |
| **Total** | **7/7** | **16** | **15** | **1** | **0** |

The single failure was an LLM empty-JSON/schema rejection in the earlier Proposed attempt. It was recorded as a generation failure and did not count as a CARLA simulation. There were no invalid or incomplete CARLA results and no CARLA execution failures. All 15 counted completions actually ran in CARLA, returned valid completed results, and used a 15-second scenario (300 fixed-step samples at 0.05 seconds). The full experiment remains unstarted.

## Method and feedback audit

The runner CLI exposes exactly `random`, `search_only`, `llm_only`, `scenic_dsl`, `chatscene`, `proposed`, and `all`. The active analysis method list is the six-method set, and analysis rejects a protocol whose methods differ from it. The smoke audit also records FGBM as absent from the runner and analysis.

- **Random:** uniform parameter generation; no LLM feedback.
- **Search-only:** numeric random initialization followed by bounded, measured-diagnosis-guided parameter mutation. It does use its own numeric safety measurements for search, but not G2V's LLM semantic-feedback loop.
- **Independent LLM:** receives no previous scenario or verification. It is called without prior verification context.
- **Scenic-inspired DSL:** LLM candidate is serialized into a constrained Scenic-inspired text representation, parsed by the local adapter, and round-trip checked before scenario-schema validation. This is not parsed by the Scenic compiler and does not implement the full Extended Scenic DSL.
- **ChatScene-inspired:** explicit structured rules (`closing-speed`, `conflict-window`, `safe-spawn-gap`) influence parameter sampling. It does not reproduce ChatScene's retrieval knowledge base, Scenic rendering, trained model, or full pipeline.
- **Proposed G2V:** first prompt is unconditioned; subsequent prompt includes the previous scenario, measured verification, deterministic diagnosis, and mutation guidance. The captured follow-up verification included `collision=true`, `min_distance_m=2.7202891836350496`, `min_ttc_s=null`, and a CRITICAL risk label. Guidance asked to increase `initial_distance_m`; it changed from 15.0 m to 16.75 m and was marked adhered to. Feedback provenance is stored with the attempt/result. The missing TTC was retained as unavailable, not replaced with zero.

The smoke request captures and audit JSON provide the prompt-separation evidence: non-Proposed LLM requests had no prior verification; Proposed's initial request had none; its follow-up had measured verification. Search-only is separately documented as numeric search, not semantic LLM feedback. The two inspired adaptations are not represented as exact reproductions.

## Accounting, IDs, resume, and metrics

- `--runs 12 --target-completed 10` supplies a maximum of 12 attempt indices per method/seed and stops once 10 valid completed CARLA simulations are reached. The configured `max_retries: 2` permits at most two retries after an initial LLM request within an attempt; those retries do not add attempt indices.
- A result counts toward the target only when both `simulation_completed` and `valid` are true. Generation failures, CARLA failures, incomplete simulations, and invalid completed simulations are logged but do not count as valid completions.
- Attempts are persisted to `attempts.csv` and start/finish events to `attempt_events.jsonl`; simulation results and verifier details are persisted to `results.csv` and per-run JSON, alongside the config snapshot, metadata, and method runtime.
- Run IDs include experiment ID, method, and attempt index. Scenario IDs are generated uniquely. Smoke evidence reports unique scenario and run IDs.
- Resume uses the same experiment ID, seed, and config snapshot; terminal attempt indices are skipped and orphaned starts are finalized as interrupted. Existing tests cover completed-attempt skipping, interrupted-attempt recovery, and old results-schema append behavior.
- TTC is represented as optional. Safety aggregation coerces missing/infinite TTC to missing and uses only finite TTC values; collision, TTC, and distance rates use valid completed results. Failed attempts do not enter valid-completion denominators. Minimum distance is the verifier's ego/NPC center distance.

Random and ChatScene-inspired parameter sampling were reproducible for a fixed seed in the smoke checks. LLM sampling is not deterministic, so exact LLM output reproducibility is not guaranteed; generated IDs and actual outputs are persisted.

## Resource and execution-safety checks

Checked at audit time:

- CARLA: reachable; 0.9.15 client/server; Town10HD_Opt active.
- Ollama: HTTP API reachable; `llama3.1:8b` listed as available.
- GPU: NVIDIA GeForce RTX 3050 Ti Laptop GPU; 4096 MiB total, 2390 MiB free at check.
- C: drive: 454.27 GB free.
- Logging and resume: enabled by the existing runner; output directories are separate from historical run IDs.

Remaining risks: one of 16 historical smoke attempts was rejected by the LLM schema; further generation failures are possible and may prevent a method/seed from reaching its target within 12 attempts. The five-seed study is exploratory and low-powered. LLM sampling is nondeterministic. The map is loaded on mismatch, so CARLA must remain available and no external process should change the world during an active run. Five seeds cannot be treated as strong inferential evidence.

## Test results and fixes made

- Full test suite: **120 passed**.
- Review YAML/protocol check: passed; recorded hash matched.
- Runner and analyzer CLI help: passed; CLI exposes six methods and analyzer exposes `--protocol`.
- Prior CARLA smoke integration: 16 attempts, 15 valid completed simulations, one generation/schema failure, zero CARLA execution failures.

Audit fixes: added a separate Town10HD_Opt six-method review protocol without altering archival configuration; updated the protocol documentation; added explicit analyzer protocol selection and made it archive the selected protocol; removed stale hard-coded 250-result/four-baseline report text; added a method-list consistency guard and a test for the review YAML/protocol pairing. No full experiment was launched.

## Exact launch commands for approval

Run these from the project root using the reviewed YAML. **Do not execute until approval.** Each seed is a distinct experiment ID and output directory.

```powershell
.\.venv\Scripts\python.exe scripts\run_experiment.py --method all --runs 12 --target-completed 10 --seed 4101 --experiment-id six_method_town10hd_seed_4101 --config "results\validation\carla_smoke_20261123T064443Z\full_experiment_config_review.yaml"
.\.venv\Scripts\python.exe scripts\run_experiment.py --method all --runs 12 --target-completed 10 --seed 4102 --experiment-id six_method_town10hd_seed_4102 --config "results\validation\carla_smoke_20261123T064443Z\full_experiment_config_review.yaml"
.\.venv\Scripts\python.exe scripts\run_experiment.py --method all --runs 12 --target-completed 10 --seed 4103 --experiment-id six_method_town10hd_seed_4103 --config "results\validation\carla_smoke_20261123T064443Z\full_experiment_config_review.yaml"
.\.venv\Scripts\python.exe scripts\run_experiment.py --method all --runs 12 --target-completed 10 --seed 4104 --experiment-id six_method_town10hd_seed_4104 --config "results\validation\carla_smoke_20261123T064443Z\full_experiment_config_review.yaml"
.\.venv\Scripts\python.exe scripts\run_experiment.py --method all --runs 12 --target-completed 10 --seed 4105 --experiment-id six_method_town10hd_seed_4105 --config "results\validation\carla_smoke_20261123T064443Z\full_experiment_config_review.yaml"
```

To resume an interrupted seed, rerun its same command with `--resume`; do not change its ID, seed, or YAML. The protocol is a review candidate (`prepared_for_user_approval_not_started`), not an authorization to launch.
