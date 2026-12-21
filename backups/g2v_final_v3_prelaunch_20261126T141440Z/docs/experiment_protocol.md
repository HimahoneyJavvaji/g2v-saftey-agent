# Six-method experiment protocol (prepared for approval)

The proposed full experiment has **not** been launched and must not start until the owner approves the configuration. Its review files are:

- Runner YAML: `results/validation/carla_smoke_20261123T064443Z/full_experiment_config_review.yaml`
- Analysis/protocol JSON: `results/validation/carla_smoke_20261123T064443Z/six_method_protocol_review.json`
- Human-readable review summary: `results/validation/carla_smoke_20261123T064443Z/full_experiment_config_review.json`

The root `FINAL_EXPERIMENT_CONFIG.json` is retained as an archival configuration and names Town01. It is not authoritative for this proposed run. The default `config/config.yaml` names Town05_Opt and is also not to be used. The review YAML explicitly sets Town10HD_Opt; pass it to the runner with `--config`. The analyzer must receive the matching review JSON with `--protocol`.

## Shared configuration

- CARLA 0.9.15, configured map `Town10HD_Opt` (active server map at audit: `Carla/Maps/Town10HD_Opt`), fixed step 0.05 seconds.
- Tesla Model 3 ego and Audi TT cut-in NPC.
- Clear weather, 15-second simulation duration, ego lane 1, NPC lane 2.
- Shared scenario bounds: ego speed 20–60 km/h, NPC speed 15–60 km/h, initial distance 5–40 m, cut-in time 2–8 s, and fixed duration 15 s.
- Shared thresholds: critical TTC 1.0 s, near-critical TTC 2.0 s, minimum distance 8.0 m, lateral TTC corridor 2.5 m, high closing speed 5.0 m/s, and novelty similarity 0.995.
- Traffic density is a fixed `low` metadata label; no background traffic is spawned. All methods use the same simulator, controller, validity checks, and verifier.

The runner compares the requested map name with the live world and explicitly loads the configured map on mismatch. The same explicit review YAML is used for every seed and method; do not change the map or resume with a different config.

## Methods and budget

The active comparison contains exactly six methods, with no FGBM method:

1. `random`: uniform random valid parameter generation.
2. `search_only`: numeric random initialization and bounded diagnosis-guided mutation; no LLM semantic feedback.
3. `llm_only`: independent LLM generation with no prior verification feedback.
4. `scenic_dsl`: constrained Scenic-inspired DSL adapter, not the Scenic compiler or a reproduction of Scenic.
5. `chatscene`: generation influenced by structured driving-knowledge constraints; an inspired adaptation, not the original ChatScene system.
6. `proposed`: G2V, where subsequent LLM prompts receive the previous scenario and actual CARLA verification/diagnosis feedback.

Use independent master seeds 4101–4105. Each method/seed targets 10 **valid CARLA-completed** simulations, with at most 12 attempt indices. Failed generation and CARLA attempts are persisted but do not count as valid completions. Internal LLM retries (configured as two retries after the first request) are recorded within an attempt and do not increase the attempt-index ceiling. The target is 50 valid completions per method and 300 overall.

Each seed has a unique ID and output folder under `results/raw`: `six_method_town10hd_seed_<seed>`. The IDs are separate from existing `final_seed_4101`–`final_seed_4105` folders. Resume only the identical ID, seed, and YAML configuration. The runner skips terminal attempts and recovers orphaned starts; do not change or delete existing raw results.

Example launch and resume:

```powershell
python scripts\run_experiment.py --method all --runs 12 --target-completed 10 --seed 4101 --experiment-id six_method_town10hd_seed_4101 --config "results\validation\carla_smoke_20261123T064443Z\full_experiment_config_review.yaml"
python scripts\run_experiment.py --method all --runs 12 --target-completed 10 --seed 4101 --experiment-id six_method_town10hd_seed_4101 --config "results\validation\carla_smoke_20261123T064443Z\full_experiment_config_review.yaml" --resume
```

Repeat the first command for seeds 4102, 4103, 4104, and 4105, changing both `--seed` and the matching ID suffix. Do not start these commands before approval.

## Metric denominators

- Critical discovery: collision or finite minimum TTC below 1.0 s, divided by valid completed simulations.
- Collision and safety-violation rates: divided by valid completed simulations.
- CARLA completion and valid completion: divided by attempt rows.
- Scenario validity: valid completed simulations divided by CARLA-completed simulations.
- Invalid generation or completed-but-invalid outcomes are counted by unique attempt, not by repeated records.
- Minimum TTC is the per-run minimum finite projected longitudinal TTC within the 2.5 m lateral conflict corridor. Missing TTC remains missing, never zero; finite counts are reported.
- Minimum distance is the minimum measured Euclidean distance between ego and NPC vehicle centers.
- Failed attempts are excluded from valid-completion denominators.

## Statistical analysis

Master seed is the independent unit. Aggregate scenario outcomes within each seed/method before inference. Report mean, median, sample standard deviation, and seed-bootstrap 95% confidence intervals. Compare the proposed method with each of the five baselines using paired two-sided Wilcoxon signed-rank tests, paired rank-biserial effect sizes, and Holm correction across five comparisons within each metric. Fewer than three paired seeds is insufficient; five seeds remain exploratory and low-powered.

After all runs are complete, analyze them with the same protocol JSON:

```powershell
python scripts\analyze_seeded_comparison.py --experiment-ids six_method_town10hd_seed_4101 six_method_town10hd_seed_4102 six_method_town10hd_seed_4103 six_method_town10hd_seed_4104 six_method_town10hd_seed_4105 --output-dir results\processed\six_method_town10hd_comparison --protocol results\validation\carla_smoke_20261123T064443Z\six_method_protocol_review.json
```

Critical-scenario discovery is desirable for a validation generator; a higher collision rate alone is not evidence of quality or operational danger. These are scenario-discovery results, not a safety certification of an AV controller.
