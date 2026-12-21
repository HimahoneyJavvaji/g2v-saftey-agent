# Literature and experimental comparison plan

Source-checked representative papers and the explicit boundary between published and local results are now documented in [`LITERATURE_COMPARISON.md`](../LITERATURE_COMPARISON.md). This file remains the methodology checklist; do not treat it as a numerical comparison table.

## A. Literature comparison (reported findings; not a head-to-head test)

| Technique family / representative uploaded paper | Technique reported in the paper | Typical paper-level evaluation | Can its reported numbers be compared directly with our CARLA values? |
|---|---|---|---|
| Random scenario generation | Random sampling from a scenario parameter space | Critical-event discovery, collision rate, coverage | Only when rerun with the same scenario space, simulator, AV under test, and budget |
| Search-based / adversarial testing (e.g., DriveFuzz and other AV fuzzing papers) | Search/fuzzing or adversarial exploration to expose failures | Failure discovery, coverage, time to failure, crash/failure rate | No, unless the method is reimplemented or the setup is made equivalent |
| ChatScene (CVPR 2024) | LLM + knowledge retrieval to produce Scenic-style safety-critical scenarios | Safety-critical scenario generation and collision-related evaluation | No direct numerical comparison across different setups |
| DiffScene (AAAI 2025) | Diffusion generation guided by adversarial objectives and constraints | Risk, realism, transferability and other scenario-quality measures | No; different model, data, and setup |
| Interactive diffusion-based scenario generation | Interaction encoding plus diffusion refinement | avgADE, avgFDE, avgMR, min-TTC distribution, dangerous-scene ratio, downstream collision reduction | No; trajectory-fidelity metrics require ground-truth trajectories and are not equivalent to our current metrics |
| LLM-based scenario generation / simulation pipeline | LLM translates natural language into structured or executable scenarios | Scenario validity, simulation execution and paper-specific safety measures | Only compare reported context and metrics; do not imply shared test conditions |
| Knowledge-guided scenario generation (e.g., KG-ASG) | Knowledge graph or interaction knowledge guides scenario construction | Safety-critical yield, diversity, realism or paper-specific metrics | No direct numerical comparison unless reproduced |
| Simulation-based runtime verification | Monitor runtime traces against formal or rule-based safety properties | Property violations, monitor correctness, detection latency | Complements scenario generation; not the same task, so do not rank using one shared score without a defined protocol |

**Important:** This table is a planning framework. For the final manuscript, verify each selected paper's exact title, year, method, dataset/simulator, and numeric result against the paper itself. Use “not reported” rather than inventing missing values. Literature-reported results should be kept distinct from results reproduced by our code.

## B. Methods currently executable in this project

| Method ID | What the code does | Role in the controlled experiment |
|---|---|---|
| `random` | Samples valid scenario parameters randomly | Simple baseline |
| `search_only` | Starts randomly, then applies bounded parameter mutation based on measured safety diagnosis; no LLM | Simplified search-based baseline, not a reproduction of a named published algorithm |
| `llm_only` | Generates independent scenarios with the configured LLM and no prior verification feedback | LLM baseline |
| `proposed` | Supplies previous scenario, measured verification and diagnosis to the LLM for next-scenario generation | LLM feedback baseline / proposed closed-loop approach |
| `fgbm` | Accepts a novel feedback-compliant LLM candidate or falls back to bounded mutation | Feedback-Guided Bounded Mutation; experimental proposed variant |

## C. Common metrics recommended for all local methods

- Critical-scenario rate = critical completed scenarios / completed simulations.
- Collision rate = simulations with a collision / completed simulations.
- Completion rate = completed simulations / requested attempts.
- Invalid-attempt rate = invalid attempts / requested attempts.
- Minimum TTC and minimum inter-vehicle distance: report distribution and robust summaries (median, IQR), and mean/standard deviation where useful.
- Redundancy rate and parameter-space diversity, with exact operational definitions stated.
- Runtime per completed scenario and fallback rate.
- For pairwise claims, report confidence intervals, effect sizes and multiplicity-adjusted statistical tests.

Accuracy, precision, recall and F1 are classification metrics. They should only be included if a separate, well-defined classifier is evaluated against independently labelled ground truth (for example, predicted critical/non-critical vs. a prespecified oracle label). They are not general-purpose measures of scenario-generator quality.

## D. Fair evaluation checklist

1. Same CARLA version, map, ego agent, scenario bounds, safety thresholds, simulation duration and scenario budget.
2. Use multiple random seeds where practical; isolate scenario memory by method.
3. Log every requested attempt, including generation failures and invalid scenarios.
4. Do not tune a baseline using test outcomes unavailable to the other methods.
5. Report all methods, including results that do not favour the proposed approach.
6. Do not claim superiority over a paper's published percentage unless the method is reproduced under comparable conditions.
