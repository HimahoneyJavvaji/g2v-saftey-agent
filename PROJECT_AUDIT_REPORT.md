# PROJECT AUDIT REPORT

## Scope and evidence

This report audits the project read-only. No source code, result data, configuration, report, or graph was modified during the audit.

The authoritative published analysis is [results/final_analysis/](C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/results/final_analysis):

- Master scenario records: [results/final_analysis/raw/final_experiment_master.csv](C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/results/final_analysis/raw/final_experiment_master.csv)
- Combined attempts: [results/final_analysis/raw/attempts.csv](C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/results/final_analysis/raw/attempts.csv)
- Frozen configuration: [results/final_analysis/FINAL_EXPERIMENT_CONFIG.json](C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/results/final_analysis/FINAL_EXPERIMENT_CONFIG.json)
- Final report: [results/final_analysis/FINAL_EXPERIMENT_REPORT.md](C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/results/final_analysis/FINAL_EXPERIMENT_REPORT.md)
- Statistical comparison: [results/final_analysis/processed/statistical_comparison.csv](C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/results/final_analysis/processed/statistical_comparison.csv)

The raw source experiment folders are [results/raw/final_seed_4101/](C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/results/raw/final_seed_4101) through [results/raw/final_seed_4105/](C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/results/raw/final_seed_4105).

## 1. Project architecture overview

The project is organized as:

1. `src/scenario/` creates and validates cut-in scenarios.
2. `src/llm/` builds prompts and calls Ollama.
3. `src/feedback/` diagnoses measured outcomes and stores recent scenario history.
4. `src/carla_sim/` starts/controls CARLA actors and collects per-tick samples.
5. `src/verification/` calculates TTC, distance, closing speed, and risk classification.
6. `src/experiments/runner.py` runs each method, records attempts/results, and resumes interrupted work.
7. `src/analysis/metrics.py` and `src/analysis/statistics.py` calculate seed and method summaries.
8. `scripts/analyze_seeded_comparison.py` combines independent-seed data and generates reports/graphs.

The implemented methods are:

- Random: bounded uniform parameter sampling.
- Search-only: random initial scenario followed by bounded diagnosis-driven mutation.
- LLM-only: independent Ollama generation with no scenario memory or measured feedback.
- Proposed: Ollama generation conditioned on previous verification, deterministic diagnosis, mutation guidance, and recent history.
- FGBM: proposed flow with deterministic mutation fallback if LLM generation or candidate selection fails.

## 2. Source-code audit findings

### 2.1 Scenario generation and schema

The common cut-in schema is strict and rejects extra fields in [src/scenario/schema.py](C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/src/scenario/schema.py), `CutInScenario`.

The parameters are bounded at:

- Ego speed: 20–60 km/h
- NPC speed: 15–60 km/h
- Initial distance: 5–40 m
- Cut-in time: 2–8 s
- Simulation duration: fixed at 15 s
- Ego/NPC lanes: 1 and 2
- Weather: clear
- Traffic density: low

LLM responses are normalized and revalidated in [src/scenario/llm_generator.py](C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/src/scenario/llm_generator.py), `LLMGenerator.generate()` and `_validate_config_bounds()`. This is technically appropriate.

### 2.2 Feedback and memory

Measured results, rather than predictions, are converted into deterministic guidance in [src/feedback/diagnosis.py](C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/src/feedback/diagnosis.py), `diagnose()`.

Memory stores completed scenarios and calculates normalized L1 distance in [src/feedback/memory.py](C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/src/feedback/memory.py), `ScenarioMemory.is_duplicate()`.

The proposed and FGBM methods receive the latest ten scenario records in prompts. The memory is method-specific. This is initialized separately for each method in [src/experiments/runner.py](C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/src/experiments/runner.py), `ExperimentRunner.run()`.

The LLM-only method explicitly passes no memory, as documented in `run()`.

### 2.3 CARLA simulation and TTC

CARLA execution and per-tick sampling are in [src/carla_sim/simulator.py](C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/src/carla_sim/simulator.py), `CarlaSimulator.run()`.

The TTC implementation is in [src/verification/ttc.py](C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/src/verification/ttc.py). It:

1. Projects the vehicle gap onto the ego forward direction.
2. Measures lateral separation on the ego right direction.
3. Marks TTC unavailable outside the 2.5 m lateral corridor.
4. Marks TTC unavailable for separating or effectively non-closing motion.
5. Takes the minimum finite TTC from per-tick samples in [src/verification/safety_verifier.py](C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/src/verification/safety_verifier.py), `verify_samples()`.

This is a simplified projected TTC surrogate, not a swept-volume collision predictor. The report appropriately warns that it is a scenario-severity measure.

### 2.4 Resume mechanism

The resume mechanism in [src/experiments/runner.py](C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/src/experiments/runner.py):

- Checks archived configuration equality.
- Checks archived master seed equality.
- Recovers unfinalized starts.
- Skips terminal iterations.
- Restores the latest scenario and diagnosis.
- Does not rerun valid completed result rows.

The independent final data contains no duplicate result or attempt keys, so this mechanism did not introduce duplicates in the audited final run.

### 2.5 Analysis pipeline

The method summaries are in [src/analysis/metrics.py](C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/src/analysis/metrics.py), `summarize()`.

Seed-level aggregation is in [src/analysis/statistics.py](C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/src/analysis/statistics.py), `seed_level_metrics()`.

Paired comparisons are in `compare_seed_metrics()`.

## 3. Experiment-data verification

### 3.1 Final counts

The master data contains:

- 250 result rows.
- 250 unique run IDs.
- 250 unique scenario IDs.
- 10 valid completed rows for every method and every one of the five master seeds.
- 253 combined attempt rows: 250 completed and 3 interrupted.
- 253 unique run IDs in the attempt log.
- 0 duplicate run IDs or scenario IDs.
- 0 duplicate master-seed/method/iteration attempt keys.

The seed-by-method matrix is therefore complete:

| Master seed | Methods with 10 valid completed runs |
|---|---|
| 4101 | 5 |
| 4102 | 5 |
| 4103 | 5 |
| 4104 | 5 |
| 4105 | 5 |

The maximum seed/method attempt count observed was 11, below the 12-attempt ceiling.

### 3.2 Interrupted attempts

Three attempts are persisted as `interrupted`:

- Proposed seed 4101, iteration 1.
- LLM-only seed 4102, iteration 10.
- FGBM seed 4102, iteration 10.

They are validly treated as attempts, not completed simulations. They do not correspond to result rows and their generation times are not artificially supplied.

The remaining 250 attempt records are completed. These records reconcile exactly to the 250 master result rows.

### 3.3 Data integrity verdict

No missing, duplicate, or rerun-count problem was confirmed in the final authoritative dataset.

## 4. Metric formula verification

Mathematical formulas below use valid completed runs as the denominator where stated.

### 4.1 Critical-scenario discovery rate

Implementation: [src/analysis/metrics.py](C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/src/analysis/metrics.py), `summarize()` and [src/analysis/statistics.py](C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/src/analysis/statistics.py), `seed_level_metrics()`.

Formula:

\[
C = 100 \times \frac{\sum_i [collision_i \lor (TTC_i \leq 1.0)]}{N_{valid}}
\]

This implementation matches the raw data. Overall: random 6/250 = 6%, proposed 2/250 = 4%, search/LLM/FGBM 0/250.

Seed-level recalculation matched the seed-level CSV.

### 4.2 Collision rate

Formula:

\[
R_{collision}=100\times\frac{\sum_i collision_i}{N_{valid}}
\]

This matches the raw data and existing report.

### 4.3 Safety-violation rate

Formula:

\[
R_{safety}=100\times\frac{\sum_i [
collision_i \lor (TTC_i<1.0) \lor (distance_i<8.0)
]}{N_{valid}}
\]

Implementation matches the code and the report. Independent recalculation gives 100% for all five methods because every valid final row has minimum inter-vehicle distance below 8 m. This is a non-discriminatory metric in the current sample, not evidence that the formula is wrong.

### 4.4 Minimum TTC

The TTC for a run is the minimum finite projected TTC:

\[
TTC_{run}=\min_t\ TTC_t
\]

Non-finite TTC values remain missing and are excluded. TTC comparisons require lateral separation inside the 2.5 m corridor.

No missing TTC value was imputed. Independent values matched the report:

- Random: 6 finite TTC observations, mean 20.182 s at method-seed aggregate level.
- Proposed: 3 finite observations, mean 2.071 s.
- Search-only, LLM-only, FGBM: no finite TTC observations.

The report's mean TTC is appropriate when interpreted as mean only among finite observations. It should not be interpreted as a mean TTC for all 250 scenarios.

### 4.5 Minimum inter-vehicle distance

Implementation: [src/verification/distance.py](C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/src/verification/distance.py) and `verify_samples()` in [src/verification/safety_verifier.py](C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/src/verification/safety_verifier.py).

Formula:

\[
d_{run}=\min_t \sqrt{(x_{ego,t}-x_{npc,t})^2+(y_{ego,t}-y_{npc,t})^2}
\]

Method means independently matched the final summary.

### 4.6 Scenario redundancy

Formula:

\[
R_{redundancy}=100\times
\frac{\#\{rows:\ duplicate\_flag=true\}}
{\#generated\ result\ rows}
\]

The implementation in [src/analysis/metrics.py](C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/src/analysis/metrics.py) `summarize()` averages duplicate flags over the method result group. Independent recalculation matched the report.

The memory's duplicate threshold corresponds to normalized L1 distance at or below 0.005. With a frozen 0.995 similarity threshold, this is internally consistent.

### 4.7 Parameter-space diversity

Formula:

\[
D=\frac{2}{n(n-1)}
\sum_{i<j}
\frac{1}{5}\sum_{k=1}^{5}
\left|
\frac{x_{ik}-b_k}{r_k}
-\frac{x_{jk}-b_k}{r_k}
\right|
\]

Implementation: [src/analysis/metrics.py](C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/src/analysis/metrics.py), `diversity()`.

The fixed simulation duration is included in the five-coordinate denominator, but it always contributes zero because it is fixed at 15 s. This does not change the method ranking calculation, but it understates the normalized diversity by including an invariant coordinate.

Independent recalculation matched the existing report.

### 4.8 Parameter-space coverage

For each numeric parameter:

\[
Coverage_k=100\times
\frac{\max_k x-\min_k x}{upper_k-lower_k}
\]

The aggregate is the unweighted mean of four variable marginal spans:

\[
Coverage= \frac{Coverage_{ego}+Coverage_{npc}+Coverage_{distance}+Coverage_{cutin}}{4}
\]

Implementation: [src/analysis/metrics.py](C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/src/analysis/metrics.py), `parameter_space_coverage()`.

This is marginal range coverage. It does not measure joint combinations or probability-space coverage. Independent recalculation matched [results/final_analysis/processed/parameter_space_coverage.csv](C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/results/final_analysis/processed/parameter_space_coverage.csv).

### 4.9 Valid simulation completion rate

The implementation reports both scenario validity among completed runs and valid completion among attempts.

\[
Validity=100\times\frac{N_{valid}}{N_{CARLA\ completed}}
\]

\[
ValidCompletion=100\times\frac{N_{valid}}{N_{attempts}}
\]

Both were 100% for random/search and 98.182% for LLM/proposed/FGBM where interrupted attempts appear. Independent recalculation matched the report.

### 4.10 Scenario-generation time

Generation time is the mean of attempt-level generation wall-clock times, including LLM call/validation and non-LLM generators.

\[
T_{generation}=\frac{1}{N_{attempt}}\sum_j t_j
\]

This includes the successful generation and interrupted/recovered attempts according to the attempt CSV.

The proposed mean is dominated by a 7277.305 s seed 4104 attempt that accounts for 86.2% of recorded proposed time. This is a real outlier and is explicitly reported. It must not be removed. It makes the proposed method's average generation-time result highly unstable.

## 5. Statistical analysis verification

The independent unit is the master seed. The analysis correctly:

- Aggregates each method/seed before inference.
- Uses five seed-level observations for seed-aggregate comparisons.
- Uses paired differences for the proposed method versus baselines.
- Uses exact signed-rank enumeration rather than a large-sample approximation.
- Removes zero differences before rank formation, which is standard.
- Sets p=1 and rank-biserial effect 0 for all-zero paired differences.
- Applies Holm correction within each metric across the four baseline comparisons.
- Supplies paired seed bootstrap confidence intervals.

No statistically significant Holm-adjusted result was found in the audited final table.

The TTC comparison is insufficient for inference: only some seeds contain finite TTC values. In particular, proposed vs random has 2 paired finite seed observations and the report correctly labels it insufficient. Search-only, LLM-only, and FGBM have no paired finite TTC observations.

Only five seeds provide low inferential power. The Wilcoxon and bootstrap results are exploratory. The data do not justify a strong publication claim of general improvement.

## 6. Baseline fairness analysis

Fairness is largely preserved:

- All methods share Town01, fixed delta time, vehicle blueprints, weather, cut-in structure, and safety thresholds.
- All methods share seed 4101–4105 and the same 10-target/12-attempt budget.
- All method/seed cells reached 10 valid results.
- Proposed and FGBM received feedback, as intended.
- LLM-only receives no memory or feedback.
- Search-only receives measured feedback and deterministic mutation.
- FGBM is allowed an additional fallback mechanism; it does not change the valid CARLA simulation count or safety verifier.

The methods are not perfectly comparable in every execution cost because Ollama call latency is inherent to the LLM methods. That is part of the evaluation.

The random, search-only, and LLM-only baselines must be described exactly as implemented. They are not unfair merely because they differ in generation strategy.

Potential fairness issues:

1. Generation-time comparisons include interrupted generation attempts only when a generation time was persisted. **Medium.**
2. The proposed method's 7277 s outlier causes an unstable total/runtime metric. It is fair to report, but not an informative steady-state time. **High.**
3. The safety violation metric is 100% for every method, so it cannot distinguish methods in this experiment. **High.**
4. "Five independent seeds" is valid, but the five seed batches are small for strong statistical inference. **High.**

## 7. List of calculation errors

No confirmed incorrect arithmetic formula or denominator mismatch was found in the authoritative final analysis.

One calculation limitation is not a formula error: parameter-space coverage is only marginal range coverage and does not establish joint parameter coverage.

One presentation limitation is not a formula error: diversity includes a fixed-duration coordinate in the normalization denominator, reducing the numerical scale. This fixed coordinate contributes no distance.

No missing TTC observations were replaced or imputed.

No final result row was fabricated or excluded.

## 8. List of implementation bugs

No confirmed result-correctness bug was found.

The following implementation or reliability issues require attention but are not confirmed data-corruption bugs:

### Medium — Duplicate definition ambiguity

**Location:** [src/feedback/memory.py](C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/src/feedback/memory.py), `ScenarioMemory.is_duplicate()`.

The configuration calls this a `similarity_threshold`, but implementation converts it to a maximum normalized L1 difference `1.0 - threshold`. The report separately calls it a similarity threshold. This is internally consistent; however, naming is easy to misinterpret and should be standardized as a distance threshold.

### Medium — Fixed diversity coordinate

**Location:** [src/analysis/metrics.py](C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/src/analysis/metrics.py), `diversity()`.

All diversity vectors contain `simulation_duration_s`, although the frozen experiment fixes it at 15 s. The implementation includes an invariant coordinate in the denominator, diluting the diversity value.

### Medium — TTC missingness

**Location:** [src/verification/safety_verifier.py](C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/src/verification/safety_verifier.py), `verify_samples()`.

TTC is missing outside the lateral corridor or without effective closing motion. Missing values are handled correctly and excluded from mean TTC, but inferential analyses may still be misleading if the missingness is related to the outcome. This is a reporting limitation, not a missing-value imputation error.

### Medium — Generation-time outlier sensitivity

**Location:** [src/experiments/runner.py](C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/src/experiments/runner.py), `run()` and [src/analysis/metrics.py](C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/src/analysis/metrics.py), `summarize()`.

The proposed generation-time mean is dominated by one real 7277 s attempt. Robust medians and quantiles should be retained beside the arithmetic mean.

### Low — Duplicate TTC import

**Location:** [src/carla_sim/simulator.py](C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/src/carla_sim/simulator.py), imports near line 11.

`projected_time_to_collision` is imported twice. It is a code-quality issue and does not affect calculations.

### Low — Resume/RNG sequence documentation

**Location:** [src/experiments/runner.py](C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/src/experiments/runner.py), `run()`.

The resume and RNG behavior should be documented more precisely, especially which random draw sequences are retained and which terminal iteration rows advance the generator. No duplicate or seed-count problem was confirmed.

## 9. Recommended algorithm improvements

### 9.1 Use uncertainty-aware feedback candidate selection

**Current implementation:** Proposed asks the LLM to change one guided parameter according to a deterministic diagnosis.

**Weakness:** The 4104 outlier and low guidance adherence show that prompt guidance does not reliably control candidate behavior.

**Recommendation:** Add an LLM call timeout and bounded structured-output retry budget. Cache and validate guidance compliance before CARLA. If the candidate does not follow guidance, either retry once or call deterministic bounded mutation fallback. This should be a pre-CARLA validation step.

**Files:** [src/scenario/llm_generator.py](C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/src/scenario/llm_generator.py), [src/scenario/feedback_generator.py](C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/src/scenario/feedback_generator.py), [src/llm/client.py](C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/src/llm/client.py).

**Test:** Unit-test malformed JSON, timeout, guidance-direction compliance, duplicate rejection, and fallback behavior.

**Fairness:** Equal fallback/validation budgets must be frozen for proposed and FGBM, and disclosed separately from CARLA attempts.

### 9.2 Improve duplicate avoidance

**Current implementation:** History is one-dimensional normalized L1 and the proposal relies on prompt instruction plus post-generation duplicate measurement.

**Weakness:** It has no explicit diversity objective and can repeat regions of the parameter space.

**Recommendation:** Score candidates by novelty and coverage, while preserving validation. Use a small candidate batch and select the novel candidate with the highest target-severity uncertainty or lowest recent-neighbor density.

**Files:** [src/feedback/memory.py](C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/src/feedback/memory.py), [src/scenario/feedback_generator.py](C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/src/scenario/feedback_generator.py).

**Test:** Synthetic duplicate clusters, boundary values, recent-history expiry, and a space-filling metric.

**Fairness:** Do not add memory only to the proposed method unless it is also considered part of the stated method and the other baselines remain intentionally independent.

### 9.3 Separate safety discovery from proximity thresholding

**Current implementation:** Almost every final run is marked a safety violation because minimum distance is below 8 m.

**Weakness:** Safety violation rate cannot distinguish generators.

**Recommendation:** Report collision, low TTC, and small-distance components separately. Keep the combined metric as a secondary descriptor.

**Files:** [src/verification/safety_verifier.py](C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/src/verification/safety_verifier.py), [src/analysis/metrics.py](C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/src/analysis/metrics.py).

**Test:** Verify that component counts reconcile exactly to combined flags and missing TTC is never counted as low TTC.

### 9.4 Add robust generation-time reporting

**Current implementation:** Arithmetic mean and bootstrap CI only.

**Recommendation:** Add median, interquartile range, geometric mean, and a trimmed mean. Retain the raw outlier and report it.

**Files:** [src/analysis/statistics.py](C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/src/analysis/statistics.py), [scripts/analyze_seeded_comparison.py](C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/scripts/analyze_seeded_comparison.py).

### 9.5 Improve parameter-space diversity metric

**Current implementation:** Five normalized coordinates, including fixed duration.

**Recommendation:** Use the four variable numeric coordinates only, or explicitly add a metric for both four-variable diversity and a full joint coverage grid.

**Files:** [src/feedback/memory.py](C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/src/feedback/memory.py), [src/analysis/metrics.py](C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/src/analysis/metrics.py).

**Test:** Compare fixed-coordinate and variable-only diversity on synthetic datasets. Retain a backward-compatible legacy metric until the final metric is frozen.

### 9.6 Add candidate timeout and cost budget

**Current implementation:** Ollama timeout is 120 s but an attempt took hours, indicating the timeout may not bound all stages or recovery behavior.

**Recommendation:** Add per-attempt wall-clock budget, request cancellation, bounded retries, and a measured end-to-end generation deadline.

**Files:** [src/llm/client.py](C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/src/llm/client.py), [src/experiments/runner.py](C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/src/experiments/runner.py).

**Test:** Inject slow/unresponsive Ollama tests and verify attempt cancellation and fallback remain terminal and recorded.

## 10. Exact files requiring modification

No source change is recommended as an immediate data correction. Future implementation improvements would modify:

1. [src/scenario/llm_generator.py](C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/src/scenario/llm_generator.py)
2. [src/scenario/feedback_generator.py](C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/src/scenario/feedback_generator.py)
3. [src/llm/client.py](C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/src/llm/client.py)
4. [src/feedback/memory.py](C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/src/feedback/memory.py)
5. [src/verification/safety_verifier.py](C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/src/verification/safety_verifier.py)
6. [src/analysis/metrics.py](C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/src/analysis/metrics.py)
7. [src/analysis/statistics.py](C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/src/analysis/statistics.py)
8. [scripts/analyze_seeded_comparison.py](C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/scripts/analyze_seeded_comparison.py)
9. [src/experiments/runner.py](C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/src/experiments/runner.py)

## 11. Recommended new experiment protocol

Before a publishable final run:

1. Freeze method code, configuration, prompts, safety thresholds, and analysis scripts with a content hash or release tag.
2. Use at least 30 independent master seeds. Five seeds are adequate only for an exploratory pilot.
3. Pre-register the primary metric. A good primary metric would be critical discovery rate or a component-specific metric, not overall safety-violation rate.
4. Pre-register TTC missingness rules and report the finite TTC count per seed.
5. Use 10 valid completed runs per seed/method as the target.
6. Retain a maximum-attempt ceiling of 12 or justify a larger frozen budget consistently for all methods.
7. Record all starts, finishes, interruptions, generation retries, fallback events, and CARLA failures.
8. Disallow removal of interrupted or failed runs unless a pre-registered reason applies.
9. Analyze at the seed level, not the simulation level.
10. Apply Holm correction to predeclared paired comparisons.
11. Report mean and median TTC, method-level TTC finite counts, bootstrap intervals, exact paired ranks, and effect sizes.
12. Increase the out-of-seed holdout test. Do not tune to 4101–4105.
13. Compare the same Ollama model, sampling settings, timeout, and retry budget where LLM use is relevant.
14. Add a pilot study and a main experiment so pilot seeds are not used in the final inferential claim.

## 12. Overall assessment of research-paper readiness

The implementation and final data are internally consistent for an exploratory comparison. Counting, duplicate keys, seed aggregation, safety formulas, TTC missingness, and freeze targets were not found to be incorrect.

The strongest limitations are:

- Only five independent seeds.
- No statistically significant corrected result.
- Safety-violation rate is 100% for every method.
- Proposed mean generation time is dominated by an extreme outlier.
- TTC is missing for most or all seeds in three methods.
- The random baseline is descriptively stronger than proposed for critical discovery.
- The proposed method's guidance adherence is only 33–67% in several seeds.

The current paper should describe the result as an exploratory technical pilot and should not claim a generalizable or statistically significant improvement.

## Severity classifications

No Critical finding was confirmed.

**High:**
- Five-seed inferential power is low.
- Safety-violation metric is non-discriminatory.
- Proposed generation-time outlier makes runtime comparison unstable.
- TTC missingness limits method comparisons.

**Medium:**
- Duplicate threshold terminology.
- Fixed-coordinate diversity dilution.
- Robust-generation-time reporting.
- Resume documentation.

**Low:**
- Duplicate TTC import.
