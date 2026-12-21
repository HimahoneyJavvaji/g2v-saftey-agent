# Implementation revision notes (pre-publication audit)

This revision is intended to produce a fair, auditable experiment. It does not contain new CARLA results and does not claim that FGBM is more accurate until the experiments are run.

## Changes

1. **Method-history isolation:** each method writes to its own `scenario_memory_<method>.jsonl`. Random, LLM-only, prompt-feedback, and FGBM runs no longer contaminate one another's recent history or duplicate checks.
2. **Attempt-level accounting:** `attempts.csv` stores one row per requested run, including generation, simulation, and verification failures. `results.csv` stores completed simulation records.
3. **TTC geometry correction:** TTC uses the projected longitudinal gap and only reports a finite TTC while the vehicles are within the configured lateral conflict corridor. This is still a simplified indicator and not a full swept-volume collision predictor.
4. **Ego speed control:** CARLA Traffic Manager speed difference is derived from the requested speed and the road speed limit instead of an arbitrary linear conversion.
5. **Seed handling:** the requested per-run seed is passed to CARLA Traffic Manager.
6. **Effective diversity:** weather and traffic-density metadata are excluded from parameter-space distance because the current simulator does not apply them as experimental factors.
7. **FGBM method:** the new `fgbm` method accepts a novel LLM candidate only when it follows the diagnosed mutation direction. Otherwise, or after repeated LLM generation failure, it uses a deterministic bounded mutation of the last valid scenario. Fallback use is recorded.
8. **Denominator clarity:** analysis reports requested-budget completion rate separately from validity among completed simulations.
9. **Statistical analysis:** pairwise TTC comparisons filter to valid finite values and include effect sizes, bootstrap confidence intervals, and Holm-adjusted p-values.
10. **Reproducibility:** experiment metadata records Python/platform/package versions; processed results and figures are stored inside the experiment folder rather than overwriting earlier experiment artifacts.

## Validation performed here

- Python compilation checks passed.
- Unit tests: 28 passed.
- CARLA integration, LLM inference, and all 50-run experiments were **not** executed in this environment. They must be run on the Windows machine with the configured CARLA server and Ollama model.

## Required rerun before manuscript claims

The previous paper's result table belongs to the prior implementation. In particular, TTC calculation and cross-method history handling have changed, so those old numbers must not be presented as results of this revised code. Run a new experiment and retain `results.csv`, `attempts.csv`, `metadata.json`, processed summary tables, figures, and all logs.

Pilot:

```powershell
python scripts/check_environment.py
python scripts/run_experiment.py --method all --runs 10 --seed 42
```

After the pilot, use the printed experiment ID:

```powershell
python scripts/analyze_results.py --experiment-id <EXPERIMENT_ID>
```

If the pilot is stable, run the publication experiment with 50 attempts per method and preferably repeat the full comparison with independent master seeds. Do not change TTC thresholds, duplicate threshold, or method logic after inspecting final outcomes without recording the change and rerunning all methods.

## Metrics suitable for this study

Report critical-scenario rate, collision rate, near-critical rate, mean/median minimum TTC, minimum inter-vehicle distance, redundancy, effective-parameter diversity, completion rate, simulation time, and FGBM fallback rate. Accuracy, precision, recall, and F1 are classification metrics; they should not be attached to scenario generation unless a separate risk-prediction task with independently defined labels and predictions is implemented and evaluated.

## Expanded baseline added (2026-10-26)
- Added `search_only`: random initialization followed by bounded, diagnosis-guided parameter mutation without an LLM.
- Expanded `--method all` to run five local methods: random, search_only, llm_only, proposed, and fgbm.
- Added `docs/literature_comparison_plan.md` to separate literature-reported methods from locally reproduced baselines and define fair comparison rules.
- This expands the experimental design; it does not prove that the proposed method is better. Fresh CARLA runs and statistical analysis are required before making performance claims.
