# Algorithm Improvements

## Original weakness

The original proposed method supplied feedback to the LLM, but candidate selection had four weaknesses:

1. Duplicate detection used a legacy similarity threshold without separate exact/near-duplicate reporting.
2. Diversity used all five numeric fields, including the fixed 15-second duration.
3. Candidate selection did not balance novelty, underrepresented regions, guidance, and safety relevance.
4. The 120-second Ollama setting was not accompanied by an explicit per-attempt generation deadline or a complete cancellation state.

No original baseline implementation was changed to improve the proposed result.

## Improved novelty calculation

All novelty calculations use four variable parameters:

- Ego speed
- NPC speed
- Initial distance
- Cut-in time

Simulation duration is excluded because it is fixed.

For a parameter vector \(x\), each value is normalized by its configured range:

\[
n_k(x)=\frac{x_k-low_k}{high_k-low_k}
\]

The variable normalized L1 distance is:

\[
D(x,y)=\frac{1}{4}\sum_{k=1}^{4}|n_k(x)-n_k(y)|
\]

Exact duplicates require equal normalized variable vectors. Near duplicates use configurable `near_duplicate_distance`, default 0.005 in `config/improved_proposed.yaml`.

Novelty is the mean separation from accepted recent scenarios. It is bounded to [0,1]. Region coverage divides the four dimensions into configurable grid bins (currently 4) and rewards regions with lower accepted-scenario counts.

## Candidate selection

The Proposed and FGBM methods now produce a traceable selection decision:

\[
Score = w_n Novelty+w_r Underrepresented+w_g Guidance+w_s SafetyRelevance
\]

Default weights are novelty 0.45, underrepresented region 0.25, guidance 0.20, and safety relevance 0.10. They are configurable in the improved Proposed configuration.

Safety relevance is evidence-based. It combines previous completed CARLA evidence: collision, TTC severity, minimum-distance severity, and closing-speed severity. It also measures whether the candidate moves the diagnosed field toward the guidance and whether the field belongs to the diagnosed contributing-parameter set. Missing or invalid historical evidence produces an insufficient status and zero relevance; no future candidate outcome is used.

An exact or near duplicate is not accepted as an improved candidate. A feedback-compliant novel candidate is preferred; otherwise FGBM uses the bounded deterministic mutation. The proposed method also performs the same novelty-aware selection in feedback-conditioned iterations.

## Feedback interpretation

The pre-simulation safety-relevance score uses only the previous verification result:

\[
E=0.35I(collision)+0.35S_{TTC}+0.20S_{distance}+0.10S_{closing}
\]

\[
S_{TTC}=\max(0,\min(1,(TTC_{near}-TTC)/TTC_{near}))
\]

\[
S_{distance}=\max(0,\min(1,(D_{small}-D)/D_{small}))
\]

\[
S_{closing}=\max(0,\min(1,V_{closing}/V_{threshold}))
\]

\[
S_{guide}=\max(0,\min(1,\text{directed normalized movement in the diagnosed field}))
\]

\[
S_{relevance}=E\times S_{guide}\times fieldContributionMatch
\]

Missing TTC or closing speed remains missing and contributes zero. If no completed, valid verification exists, the evidence status is `insufficient` and the relevance is zero.

The diagnosis now exposes separate booleans for collision, TTC, minimum distance, and closing speed and lists contributing scenario parameters. The actual CARLA measurements remain authoritative. The candidate-selection provenance is saved in `feedback_used.candidate_selection`.

## Timeout and recovery

The improved configuration sets a 60-second Ollama request timeout, a three-candidate generation limit, and a 60-second end-to-end generation deadline. A cancelled or timed-out Ollama request raises an explicit failure. The runner records generation failure and no successful result row is created.

Existing resume logic remains in place and still preserves interrupted and failed attempts.

## Metric corrections

The analysis now distinguishes:

- Collision rate
- TTC-critical event rate
- Minimum-distance violation rate
- Combined safety-violation rate
- Critical-scenario discovery

Diversity uses four variable parameters. Generation time reporting includes mean, median, standard deviation, and 95th percentile. Missing TTC remains missing.

## Modified source files

- `src/feedback/memory.py`
- `src/feedback/diagnosis.py`
- `src/scenario/feedback_generator.py`
- `src/scenario/llm_generator.py`
- `src/llm/client.py`
- `src/experiments/runner.py`
- `src/analysis/metrics.py`
- `src/analysis/statistics.py`
- `scripts/run_experiment.py`
