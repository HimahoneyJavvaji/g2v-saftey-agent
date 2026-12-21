# Updated Experiment Protocol

## Objective

This protocol evaluates the improved Proposed method and FGBM without changing existing frozen results or treating the old 4101–4105 data as tuning data.

## Seed allocation

- Development/tuning: 8001–8010.
- Pilot: 9001–9003.
- Independent holdout: 4201–4230 for a staged 30-seed evaluation.
- Existing 4101–4105 final data: preserve as historical data; do not tune against it.

The old 4101–4105 seeds must not be used to select a new improvement threshold after seeing holdout results.

Seed groups are enforced by `validate_seed_groups()` and `validate_experiment_seed()` in `src/config_loader.py`. `--experiment-role` must match the master's configured role. Holdout 4201–4230 are rejected for development, pilot, and tuning configurations. Holdout configuration must set `holdout_protection.freeze_before_holdout: true`. Holdout metadata records `experiment_role` and the frozen configuration snapshot. Results remain in holdout-only experiment folders.

## Shared conditions

All five methods use:

- CARLA 0.9.15
- Town01
- 0.05 fixed delta
- Clear weather
- Low traffic-density label
- Tesla Model 3 ego
- Audi TT NPC
- Ego speed 20–60 km/h
- NPC speed 15–60 km/h
- Initial distance 5–40 m
- Cut-in time 2–8 s
- Fixed 15-second simulation duration

The baseline implementations remain independently identifiable. Only the improved configuration and proposed/FGBM selection logic affect the improved Proposed and FGBM paths.

## Budget

For every seed and method:

- Target: 10 valid completed simulations.
- Maximum: 12 attempt iterations.
- Stop when 10 valid runs are reached or 12 attempts are exhausted.
- Do not add attempts for a proposed-method advantage.

## Metrics

The unit of inference is master seed. Scenario observations are aggregated within each seed/method.

- Collision rate: valid runs containing collision / valid runs.
- TTC-critical event rate: valid runs with finite TTC below 1.0 s / valid runs.
- Minimum-distance violation rate: valid runs with minimum distance below 8 m / valid runs.
- Combined safety violation: union of collision, low TTC, and low distance / valid runs.
- Critical-scenario discovery: collision or finite low-TTC event / valid runs.
- Redundancy: duplicate candidate rows / generated result rows.
- Variable diversity: mean pairwise variable-parameter normalized L1 distance over four variable fields.
- Marginal coverage: observed range divided by frozen range, averaged across four variable fields.
- Joint coverage: separately report occupied bins in a predeclared grid; do not call it marginal coverage.
- Valid completion: valid completed runs / all attempt rows.
- Generation time: mean, median, sample standard deviation, and 95th percentile; preserve missing values.

Missing TTC stays missing.

## Statistics

Predeclare the primary metric, preferably critical-scenario discovery or TTC-critical event rate.

For proposed versus each baseline:

- Aggregate to one value per master seed.
- Use paired two-sided exact Wilcoxon signed-rank tests.
- Report paired rank-biserial effect size.
- Report paired percentile bootstrap 95% confidence intervals.
- Apply Holm correction across the four baseline comparisons separately for each metric.
- At least three paired seeds are required for any p-value claim; five remain exploratory.

Do not claim significance or superiority unless corrected evidence supports it.

## Reproducibility

Use `config/improved_proposed.yaml`. It freezes Ollama timeout, retry/candidate limits, novelty threshold, and selection weights.

Record:

- Master seed and run seed
- Method and iteration
- Scenario parameters
- Generation duration
- Retry count
- Validation outcome
- Simulation completion
- Verification measurements
- Feedback and candidate-selection decision
- Failure stage and reason

Preserve every attempt and resume event.

## Pilot

Run unit tests first. Run a 9001–9003 pilot with at most 3 attempts per method and a target of 2 valid completed simulations. Pilot seeds are rejected if combined with the holdout role. Do not begin the 30-seed holdout until CARLA and Ollama pass the pilot and no infrastructure failures remain unexplained.

## Execution

```powershell
python scripts/run_experiment.py --method all --runs 3 --target-completed 2 --seed 9001 --experiment-id pilot_improved_9001 --experiment-role pilot --config config/improved_proposed.yaml
```

For the staged holdout, use `--experiment-role holdout` and a 4201–4230 seed/ID sequence; 12 attempts and 10 valid targets remain the fixed holdout budget.
