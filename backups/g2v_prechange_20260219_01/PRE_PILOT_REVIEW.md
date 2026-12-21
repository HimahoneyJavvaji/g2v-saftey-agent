# Pre-Pilot Review

## Scope

This review inspected the newly implemented Proposed/FGBM candidate-selection code and experiment protocol before a real CARLA pilot. No source file, existing result, configuration, or report was modified.

## 1. Safety-relevance component

### Exact inspected formula

The implementation is in [src/scenario/feedback_generator.py](/C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/src/scenario/feedback_generator.py), `candidate_selection_score()`.

It calculates:

\[
changeFraction=
\frac{|candidate[field]-previous[field]|}{\max(1,|previous[field]|)}
\]

\[
safetyRelevance=\min(1,changeFraction)
\]

\[
selectionScore=
0.45 novelty+
0.25 underrepresented+
0.20 guidance+
0.10 safetyRelevance
\]

The formula and default weights come from [config/improved_proposed.yaml](/C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/config/improved_proposed.yaml).

### Finding

The component is not a genuine safety-relevance measure. It rewards the absolute relative size of a parameter change. It does not use CARLA collision, TTC, distance, closing speed, the direction toward a known risk boundary, or any measured candidate safety outcome.

Examples:

- A 1 km/h change in a speed field can have a larger score than a 0.1 m change depending on the old value.
- It can reward a large change away from the safety-relevant direction even when `guidanceAdherent` is false.
- It gives no special credit to collision, low TTC, small distance, or closing speed findings.
- It has no pre-simulation ground truth and should not be interpreted as evidence that a candidate is safety-critical.

This component is especially weak for cut-in time and initial distance because normalization is based on the previous value rather than the fixed parameter bounds.

### Recommended technically defensible calculation

Before a candidate is simulated, genuine safety outcome is not observable. The defensible pre-simulation quantity should therefore be a **diagnosis-driven boundary-relevance score**, not an outcome prediction:

\[
movement = \frac{|newField-oldField|}{upperField-lowerField}
\]

\[
directedMovement =
\begin{cases}
 +(newField-oldField)/(upper-lower), & direction=increase\\
 -(newField-oldField)/(upper-lower), & direction=decrease
\end{cases}
\]

\[
S_{guide}=\max(0,\min(1,directedMovement))
\]

Separately convert the prior measured signal into a non-imputed bounded severity:

\[
S_{TTC}=
\begin{cases}
\min(1,\max(0,(2-TTC)/2)), & TTC finite\\
0, & TTC missing
\end{cases}
\]

\[
S_{distance}=
\min(1,\max(0,(8-distance)/8))
\]

\[
S_{closing}=
\begin{cases}
\min(1,closing/5), & closing finite\\
0, & closing unavailable
\end{cases}
\]

\[
S_{measured}=0.35 I(collision)+0.35 S_{TTC}+0.20 S_{distance}+0.10 S_{closing}
\]

\[
safetyRelevance=S_{guide}\times S_{measured}
\]

Missing TTC and missing closing speed must remain missing; only the component absent from the score becomes zero, but it must not be imputed as TTC/distance observation.

This still is not a measured safety outcome. It is a clearly named and limited diagnosis-guided score. The current formula should not remain described as safety relevance.

## 2. Original and modified FGBM comparison

### Original implementation

The original FGBM behavior is evidenced in the pre-change backup:

- [pre-change feedback_generator.py](/C:/Users/User/.copilot/session-state/ec3263e0-3f7a-48ec-9252-74b3886a128f/files/pre_improvement_backup/src/scenario/feedback_generator.py), `choose_feedback_candidate()`
- [pre-change runner.py](/C:/Users/User/.copilot/session-state/ec3263e0-3f7a-48ec-9252-74b3886a128f/files/pre_improvement_backup/src/experiments/runner.py), `ExperimentRunner.run()`

Original behavior:

1. Iteration zero: generate an LLM candidate.
2. Feedback iterations: generate an LLM candidate using previous result, diagnosis, guidance, and history.
3. LLM failure: catch the exception and continue.
4. Detect duplicate using `ScenarioMemory.is_duplicate()` with the preceding history and legacy normalized distance.
5. Accept the LLM candidate only if it is not duplicate and moves the diagnosed field in the requested direction.
6. Otherwise call `mutate_scenario()` for a fixed bounded 5%, 3%, or 10% full-range step according to diagnosis class.
7. If the deterministic mutation changes the field, mark `fallback_used=True`.
8. If mutation cannot change the field but a candidate exists, retain the candidate and mark fallback false.
9. Run the same CARLA and verification path as every method.

### Modified behavior

The modified FGBM behavior is in [src/experiments/runner.py](/C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/src/experiments\runner.py), `run()` and [src/scenario/feedback_generator.py](/C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/src/scenario/feedback_generator.py), `select_feedback_candidate()` and `choose_feedback_candidate()`.

Behavioral changes are:

1. FGBM now calls `select_feedback_candidate()` instead of calling `choose_feedback_candidate()` directly.
2. Candidate novelty is now explicitly partitioned into:
   - Exact duplicate
   - Near duplicate
   - Novelty score
   - Underrepresented-region score
   - Guidance-adherence score
   - Selection score
3. Near duplication is controlled by `improved_proposed.novelty.near_duplicate_distance`, currently 0.005.
4. Exact duplicate detection compares four variable normalized parameters only.
5. Near duplicate detection compares normalized L1 over four variable parameters only.
6. The modified selection decision is stored under `feedback_used.candidate_selection`.
7. FGBM still calls the original bounded deterministic mutation when the candidate is duplicate/noncompliant.
8. FGBM still preserves the candidate at a hard parameter bound and may mark fallback false.
9. FGBM now receives the new end-to-end 60-second generation deadline and Ollama cancellation/timeout handling.
10. FGBM generation has an explicit candidate-generation limit in `LLMGenerator.generate()`.
11. The candidate-selection score is computed and logged, but it is **not** used to decide whether to accept or fallback from a candidate. The selection decision still has the original duplicate-plus-guidance logic.
12. The legacy redundancy flag in `ExperimentRunner.run()` still uses `ScenarioMemory.is_duplicate()`, not the new variable near-duplicate helper.

Near duplicate behavior differs slightly in threshold normalization:

- New method: variable L1 over four parameters: \(\frac{1}{4}\sum |n_k|\).
- Legacy method: five-coordinate L1 including fixed duration: \(\frac{1}{5}\sum |n_k|\).
- The fixed duration has zero distance, so values are close but not identical: the legacy threshold is slightly more permissive for small differences.

### Fairness and identifiability

FGBM remains independently identifiable:

- It still has the LLM candidate path.
- It still has deterministic bounded fallback.
- It records fallback separately.
- It uses the same CARLA runner, verification, scenario bounds, and 12-attempt/10-valid budget.

There are fairness concerns:

1. FGBM receives new retry/time/candidate-validation behavior that Independent LLM and/or Proposed may also receive, depending on where those settings are applied. FGBM is not disadvantaged, but the baseline must be documented as modified.
2. FGBM now has more explicit duplicate logging than the original baseline.
3. The logged weighted score is not part of acceptance, so it should not be presented as a new FGBM optimization mechanism.
4. `exact_duplicate_enabled` is currently configured but is not read by the implementation.

Overall: FGBM is still a distinct, fair method if every method is run with the same CARLA conditions and attempt target. The selection threshold and fallback behavior must be frozen and reported. It is not yet fair to call the weighted candidate score an FGBM improvement because it does not alter the FGBM decision.

## 3. Pilot-budget inconsistency

The pilot documentation is inconsistent:

- [UPDATED_EXPERIMENT_PROTOCOL.md](/C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/UPDATED_EXPERIMENT_PROTOCOL.md) says a pilot should use 2–3 attempts or 1–2 valid simulations.
- The execution command uses `--runs 12 --target-completed 10`.

The actual CLI implementation in [scripts/run_experiment.py](/C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/scripts/run_experiment.py), `main()`, and [src/experiments/runner.py](/C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/src/experiments/runner.py), `run()`:

- `--runs N` sets the maximum loop iterations.
- `--target-completed M` stops each method once M valid completed runs are reached.
- For the pilot, use `--runs 3 --target-completed 2`.

The correct command for seed 9001 is:

```powershell
python scripts/run_experiment.py --method all --runs 3 --target-completed 2 --seed 9001 --experiment-id pilot_improved_9001 --config config/improved_proposed.yaml
```

This gives at most three attempts per method and normally stops after two valid completions. It does not guarantee exactly two valid runs: interrupted, failed, or invalid attempts remain possible and must remain in the log.

## 4. Holdout seed isolation

The 30 holdout seeds 4201–4230 are named in [UPDATED_EXPERIMENT_PROTOCOL.md](/C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/UPDATED_EXPERIMENT_PROTOCOL.md).

No source or configuration implementation currently appears to tune against them:

- [config/improved_proposed.yaml](/C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/config/improved_proposed.yaml) contains fixed weights and thresholds.
- There is no code lookup or seed-specific optimization for 4201–4230.
- No 4201–4230 result folders were modified or created by this review.

However, the protocol is currently a policy statement, not an enforced technical gate:

- No source code verifies that 4201–4230 are excluded from tuning, pilot, or configuration generation.
- No configuration tracks seed role, such as development/pilot/holdout.
- `random_seed` is fixed to 4101 in the improved configuration, but the CLI `--seed` overrides the master seed.

Therefore:

- 4201–4230 are not presently being used for tuning.
- They can remain holdout seeds if the protocol is followed exactly.
- There is no implementation-level lock preventing accidental use or threshold adjustment after inspecting holdout results.
- The protocol should require immutable frozen configuration before holdout execution and prohibit result-driven changes.

The old 4101–4105 seeds are historical; the protocol also says not to tune against them. That is similarly a policy requirement rather than a technical lock.

## 5. Fairness of the five methods

### Equivalent CARLA conditions

The shared runner and simulator are in [src/experiments/runner.py](/C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/src/experiments/runner.py), `run()` and [src/carla_sim/simulator.py](/C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/src/carla_sim/simulator.py), `run()`.

All methods receive:

- The same Town01 map.
- The same fixed timestep.
- The same weather.
- The same ego and NPC blueprints.
- The same scenario bounds.
- The same validity and safety-verifier code.
- The same 12-loop-attempt ceiling and 10-valid target when the same CLI arguments are used.

Random and Search-Only do not call Ollama. Independent LLM does not receive feedback. Proposed receives feedback and novelty-aware selection. FGBM receives feedback plus bounded fallback.

### Simulation-budget concern

The runner stops on valid completed runs, not on raw attempts. This is intended to match the protocol, and all methods receive the same attempt ceiling.

No method receives extra simulation attempts by the improved code.

A risk remains: the proposed/FGBM generation logic may consume more LLM-generation time or retries before a CARLA attempt, but this is not the same as extra CARLA attempts. It must be reported separately and may affect wall-clock feasibility.

### Method-fairness conclusion

The five methods remain comparable in CARLA conditions and valid-run/attempt budgets.

FGBM retains an explicit fallback advantage/feature, as intended. It must not be described as identical to the original FGBM after the new logging and duplicate threshold are introduced.

## 6. Four-variable diversity consistency

The four variable fields are:

- Ego speed
- NPC speed
- Initial distance
- Cut-in time

The generation calculation is in [src/feedback/memory.py](/C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/src/feedback/memory.py):

- `variable_scenario_vector()`
- `variable_normalized_distance()`
- `ScenarioMemory.novelty_score()`
- `ScenarioMemory.underrepresented_region_score()`

The final-analysis calculation is in [src/analysis/metrics.py](/C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/src/analysis\metrics.py), `diversity()`.

The final-analysis value is aggregated into seed-level metrics in [src/analysis/statistics.py](/C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/src/analysis/statistics.py), `seed_level_metrics()`.

### Consistency finding

The new four-variable diversity metric is used consistently in:

- Final mean pairwise diversity.
- Seed-level diversity.
- Proposed novelty distance.
- FGBM/proposed exact and near-duplicate distance.
- Underrepresented-region calculations.

The fixed duration is excluded and no fixed coordinate dilutes the value.

The legacy `scenario_vector()` and `normalized_distance()` remain available and are still used by `ScenarioMemory.is_duplicate()`, especially for the final pre-CARLA `duplicate` flag in [src/experiments/runner.py](/C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/src/experiments/runner.py).

Because `normalized_distance()` includes a fixed-duration coordinate in a five-coordinate denominator, it can produce a slightly stricter or more permissive comparison than the new four-variable metric depending on whether the integer is compared directly. In this experiment duration is always 15, so the fixed coordinate is constant and zero-contributing. Nonetheless, the project now has two duplicate/diversity definitions:

- Four-variable variable L1: generation novelty and new exact/near duplicate.
- Legacy five-coordinate L1 including fixed duration: redundancy flag and `ScenarioMemory.is_duplicate()`.

This does not invalidate the four-variable analysis metric, but it prevents a simple claim that all duplicate and diversity calculations use one exact formula.

## Methodological concerns

1. **High:** Safety relevance currently rewards parameter-change magnitude rather than genuine safety relevance.
2. **High:** Weighted candidate score is descriptive and does not select among a candidate batch.
3. **Medium:** FGBM logs a weighted score but acceptance remains duplicate-plus-guidance; avoid reporting it as an implemented optimization.
4. **Medium:** Holdout isolation is only procedural, not technically enforced.
5. **Medium:** The protocol and execution command had a pilot-budget inconsistency.
6. **Medium:** Duplicate and redundancy use legacy and new normalized-distance implementations with slightly different denominators.
7. **Low:** `exact_duplicate_enabled` is present in configuration but unused.

## Final recommendation

# NOT READY

The implementation has passed unit tests, but the real CARLA pilot should not be launched until:

1. The Python 3.7.9/CARLA 0.9.15 environment is activated and the CARLA connection test passes.
2. Ollama and the Llama 3.1 8B model remain available.
3. The pilot command uses `--runs 3 --target-completed 2`.
4. The safety-relevance calculation is relabeled or replaced before it is presented as an algorithm improvement.
5. The holdout configuration is frozen and the seed-role allocation is enforced procedurally.

No full experiment should start until a real pilot completes successfully.
