# Pre-Pilot Fixes

## 1. Safety-relevance score

### Issue

The previous component rewarded relative parameter-change magnitude. It did not prove that the candidate addressed measured safety evidence.

### Solution

`candidate_selection_score()` now calls `evidence_based_safety_relevance()` in [src/scenario/feedback_generator.py](/C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/src/scenario/feedback_generator.py).

The score uses only the previous completed and valid CARLA verification dictionary. It does not read candidate future outcome fields.

The evidence components are:

\[
S_{collision}=I(collision)
\]

\[
S_{TTC}=
\max(0,\min(1,(TTC_{near}-TTC)/TTC_{near}))
\]
when TTC is finite.

\[
S_{distance}=
\max(0,\min(1,(D_{small}-D)/D_{small}))
\]
when minimum distance is finite.

\[
S_{closing}=
\max(0,\min(1,V_{closing}/V_{threshold}))
\]
when closing speed is finite.

The combined previous evidence is:

\[
E=0.35S_{collision}+0.35S_{TTC}+0.20S_{distance}+0.10S_{closing}
\]

Candidate response is measured against the fixed parameter bounds:

\[
G=\max(0,\min(1,\text{directed normalized change}))
\]

The field receives `1.0` if it is in the diagnosis `contributing_parameters`; otherwise it receives `0.25`.

\[
S_{relevance}=E\times G\times fieldContributionMatch
\]

This is bounded to [0,1]. Missing or invalid previous verification is `insufficient` and returns zero relevance.

### Limitation

This remains a pre-simulation diagnosis-guided score. It estimates whether a candidate responds to measured risk evidence; it does not predict or label the candidate as safety-critical.

## 2. Holdout seed protection

[src/config_loader.py](/C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/src/config_loader.py) now provides:

- `validate_seed_groups()`
- `validate_experiment_seed()`

The improved configuration separates development, pilot, and holdout seed ranges:

- Development: 8001–8010
- Pilot: 9001–9003
- Holdout: 4201–4230

Overlapping ranges are rejected during configuration loading. A master seed is rejected if it does not belong to exactly one group or if the CLI experiment role mismatches it.

Holdout execution requires `--experiment-role holdout` and `holdout_protection.freeze_before_holdout: true`.

[src/experiments/runner.py](/C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/src/experiments/runner.py) records the role in experiment metadata and rejects resume attempts with a different role.

## 3. Unified duplicate normalization

The shared four-variable utility is in [src/feedback/memory.py](/C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/src/feedback/memory.py):

\[
D(x,y)=\frac{1}{4}\sum_{k=1}^{4}|n_k(x)-n_k(y)|
\]

The fields are ego speed, NPC speed, initial distance, and cut-in time. The fixed simulation duration is excluded.

The legacy `normalized_distance()` now delegates to the shared variable-distance utility. `is_duplicate()`, exact duplicate detection, near duplicate detection, novelty, region coverage, and final analysis share the same four-variable normalization.

Exact and near duplicates remain distinct. Exact compares the normalized effective variable vectors. Near duplicate uses the configurable `near_duplicate_distance`, default 0.005.

## 4. FGBM and baseline preservation

FGBM still has:

- LLM candidate generation
- Novelty and guidance logging
- Deterministic bounded mutation fallback
- The same CARLA and verification path
- The same attempt budget

The weighted candidate score is not passed into `choose_feedback_candidate()` or used to determine acceptance. FGBM acceptance remains duplicate-plus-guidance and bounded fallback behavior.

Random, Search-Only, and Independent LLM implementations are unchanged. Shared duplicate normalization affects only duplicate calculations and fixed-duration exclusion; it does not alter Random or Search-Only generation.
