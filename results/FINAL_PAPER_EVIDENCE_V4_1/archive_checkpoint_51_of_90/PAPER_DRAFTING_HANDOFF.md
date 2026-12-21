# Paper-drafting handoff — do not draft final comparative claims

## Authoritative status

The pre-registered five-seed, six-method evaluation is blocked at **51/90** valid completed simulations. Baselines each have 9/15 valid completions across seeds 9501–9503. G2V-V4.1 has 6/15 across seeds 9501–9502; its seed-9503 attempt has a feasible generation candidate but an unresolved CARLA streaming/execution failure and no terminal result. Seeds 9504–9505 were not run.

## Defensible statements

- The original G2V-V4.1 prompt-context contamination defect was traced to structured verifier/CARLA event payloads entering model prompts and was corrected with allowlisted prompt projection and durable request tracing.
- Under the revised prompt, G2V produced six valid completed simulations over two seeds. Four of those six runs had incomplete maneuvers; maneuver completion must be reported separately from simulator completion and safety outcomes.
- The fresh traces include 33 G2V model requests, 18 rejected responses, 12 retry requests, and 17 strict feasibility rejections. These counts are not simulation counts.
- The observed pooled G2V collision count is 3/6 (50%); observed baseline counts range from 3/9 to 7/9. These denominators and seed coverage differ, so this is not a fair inferential ranking.
- Paired seed evidence is limited to 9501 and 9502. Exploratory exact Wilcoxon tests with Holm correction do not establish statistical superiority. No 95% CI is claimed from this incomplete evidence.

## Limitations

The evaluation did not complete all 90 planned runs. Seed 9503 G2V encountered repeated CARLA streaming connection refusals and a 60-second actor cleanup timeout; the underlying CARLA transport/server trigger and missing terminal attempt record are unresolved. Post-failure RPC and Ollama checks passed but cannot reconstruct failure-time streaming health. The G2V table has two independent seeds only, creating severe power and generalization limits. G2V per-attempt generation duration is unavailable. Classification metrics have no valid shared ground truth. Partial plots are checkpoint visuals, not final paper figures.

## Source files for follow-up

- Protocol and frozen configuration: `FINAL_EXPERIMENT_PROTOCOL.md`, `EXPERIMENT_CONFIGURATION.yaml`, `configurations/`
- Runtime analysis: `RUNTIME_ROOT_CAUSE_AND_FIX.md`, root-level `G2V_V4_1_RUNTIME_ROOT_CAUSE_REPORT.md`
- Metrics and limitations: `METRIC_DEFINITIONS_AND_FORMULAS.md`, `METHOD_COMPARISON.csv`, `SAFETY_METRICS.csv`, `SEED_LEVEL_RESULTS.csv`, `STATISTICAL_COMPARISON.csv`
- Raw evidence: `raw_fresh_baselines/`, `raw_fresh_g2v_v4_1/`, `runtime_logs/`
- Recalculation: `generate_partial_evidence.py`
- Experiment summary: `FINAL_EXPERIMENT_REPORT.md`

**Do not describe this as a completed six-method five-seed evaluation. Do not claim G2V is superior.**
