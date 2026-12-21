# G2V-V4.1 Development Recommendation

## Decision

**Implement a specific, isolated G2V-V4.1 development revision. Do not keep V4 unchanged, do not abandon the V4 line in favor of changing frozen V3, and do not launch a full experiment.**

The evidence justifies a narrow revision, not a claim that a different score will improve discovery. V4 completed all nine real runs, but it has a confirmed feedback-state defect: three completed simulations had a failed/uncompleted cut-in and were still used as ordinary `near_critical` or `too_safe` outcomes. In addition, the pilot shows the critical-potential score is constant after one same-class observation, the 4-D region component is nearly saturated, and 19/38 proposal responses were rejected. These are implementation/measurement issues that can be corrected and tested without changing safety thresholds or tuning to improve the nine reported numbers.

The decision is deliberately **not** to freeze V4 for the final six-method comparison. The actual pilot had 3/9 collisions and 5/9 V3-aligned safety violations; those are adverse descriptive observations from a very small pilot, not grounds for claiming a relative performance difference.

## What is and is not supported

Supported by the raw pilot:

- All nine CARLA runs completed; all nine records were verifier-valid.
- Three recorded collision outcomes occurred, each with a collision callback against the Audi TT and pre-event sample bounding-box overlap.
- Two additional runs had minimum center distance below 8 m without collision; their minimum saved Euclidean body-boundary distances were 0.345 m and 0.488 m.
- The six follow-on selected scenarios moved the recommended parameter in the recommended direction.
- Three maneuvers failed with the same logged “No unique compatible successor exists on the target lane” reason, yet the V4 outcome logic assigned ordinary safety categories.
- The log has 19 rejected responses (16 strict feasibility failures and 3 schema failures) among 38 responses. There were 11 actual second-call retry requests.
- Historical criticality `C` has no discriminatory value after a single positive/critical observation; the four-dimensional region score is 1.0 for 17 of 19 candidates.

Not established:

- That the feedback prompt caused the six aligned changes (no randomized/no-feedback comparator and no stored prompt text).
- Why the vehicles collided, why the lane successor lookup failed, or what exact values appeared in rejected proposal payloads. The payloads were not saved.
- That changing selection weights or thresholds would improve a safety metric.
- That the measured pairwise diversity or discovery rate is better or worse than a fair matched comparator.

Detailed evidence is in [`G2V_V4_PILOT_TRACE_AUDIT.md`](./G2V_V4_PILOT_TRACE_AUDIT.md), [`G2V_V4_FEEDBACK_EFFECTIVENESS_AUDIT.md`](./G2V_V4_FEEDBACK_EFFECTIVENESS_AUDIT.md), and [`G2V_V4_GENERATION_FAILURE_ANALYSIS.md`](./G2V_V4_GENERATION_FAILURE_ANALYSIS.md).

## Minimal V4.1 changes

| Change | Evidence and expected benefit | Risk/trade-off | Required tests | Independent evaluation |
|---|---|---|---|---|
| **1. Separate maneuver execution from safety validity/outcome.** Preserve every measured TTC, distance, and collision. Give a no-collision run with failed/uncompleted cut-in its own `maneuver_incomplete` outcome; do not call it `too_safe` or a negative target-maneuver example. A recorded collision or a finite TTC below the existing critical threshold remains a measured critical safety event. Make any pass/fail field reflect the frozen combined safety criteria and represent unavailable measurements as unknown. | 9402/1, 9403/1, and 9403/2 have `cut_in_completed=false`, `maneuver_status=failed`, but are treated as ordinary safety feedback. 9403/1 is called `too_safe` despite no completed cut-in. 9401/1 and 9401/2 have distance violations but `safety_verification_pass=true`. Separating these concepts prevents false safe/negative feedback without discarding evidence. | More outcome categories; downstream candidate ranking may have fewer labeled examples. A maneuver failure should not conceal an independently measured collision or critical TTC. | Table-driven tests across complete/incomplete, collision/no-collision, TTC below/above threshold, distance below/above threshold, and missing measurements. Assert collision and measured critical TTC remain preserved; incomplete noncritical runs are not labelled safe; no data is imputed. | Freeze definitions first. In a separate fresh-seed pilot, report maneuver completion/failure rate alongside safety metrics; audit all incomplete cases. Do not use the same nine runs to claim the change improved safety. |
| **2. Make critical-potential scoring evidence-aware without changing weights.** If the archive contains only one outcome class, set `C` to neutral 0.5 rather than assigning every candidate 1.0 or 0.0. Include positive/negative counts and effective labeled sample count in score records. For target-maneuver prediction, exclude noncritical incomplete maneuvers as negative labels; retain their raw measurements and separate status. | After a single collision, all candidates receive `C=1.0`, so the 35% term adds a constant and cannot rank them. Only the final decision in each seed sees two labels. This makes the current component appear more predictive than its sample support. | Neutralizing a one-class archive delays use of potentially useful early evidence. Keeping the original frozen weight avoids compensating for this by retuning; the score may be less differentiated. | Unit tests: empty archive, one positive, one negative, mixed outcomes, incomplete maneuver, duplicate-distance edge, and deterministic rankings. Assert the reported evidence counts match contributing records. | Use a fresh matched V4/V4.1 seed set and report calibration/ranking diagnostics as exploratory. Do not tune a probability estimator or its weight against the nine V4 pilot runs. |
| **3. Improve feasibility rejection and retry diagnostics; retain strict rejection.** Put the exact gap equation and the equivalent feasible-distance inequality in the initial prompt. On retry, include the computed gap and the rejected proposal's own relevant values/reason. Do not mutate/repair a rejected proposal into success. Persist the rejected raw/parsed response and feasibility inputs/output. | 16/19 rejected responses failed the gap gate with a negative predicted gap; the current prompt says only “gap > 2.0 m,” not the equation. Retry requests reuse the same prompt and do not expose the rejection reason. The log lacks the rejected parameters needed for precise diagnosis. | More prompt tokens and possibly slower generations; logging raw responses increases artifact size. Better hints do not guarantee the model obeys them. The hard gate remains the authority. | Prompt snapshot tests; same-response retry tests; property tests for formula/boundary; serialization tests proving response parameters and exact reason survive. Verify no rejected output reaches selection/CARLA. | On new seeds and unchanged CARLA/model settings, compare rejected-response fraction, accepted-feasible candidates per call, actual retry requests, and generation time. Keep all failures and prespecify denominators. |
| **4. Stop asking the LLM to invent `scenario_id`.** Assign the deterministic identifier after response parsing from run seed, proposal index, retry, and accepted parameters; continue strict validation for the scenario fields. | All three schema failures are numeric `scenario_id` values. V4 already replaces a valid LLM-provided ID with its deterministic ID after validation. | Parser behavior changes; must ensure malformed/duplicate parameter candidates remain rejected and IDs remain unique where intended. | Tests for numeric/missing IDs, invalid required scenario fields, deterministic IDs, and repeated parameter vectors. | Count schema failures by field in the next independent pilot; do not reclassify the prior three failures as successful runs. |
| **5. Rework the exploration diagnostic, not its weight or safety thresholds.** Keep the near-duplicate threshold and all selection weights unchanged initially. Replace or supplement the four-variable joint-cell `R` score with a pre-specified marginal/continuous coverage diagnostic, or leave `R` neutral until it can discriminate. Version and freeze the choice before a new pilot. | With 4 bins in each of 4 dimensions there are 256 joint cells, while history has at most two rows per seed; `R=1.0` for 17/19 ranked candidates. The 0.005 duplicate filter rejected no candidates; nearest distance among the nine selected vectors is 0.0417. | A different coverage score changes rankings even with unchanged weights; marginal coverage can encourage movement that is not safety-relevant. Novelty and coverage can duplicate each other's role. | Offline synthetic archive tests comparing score variation as dimensions/cells become occupied; bounds, determinism, and tie-breaking tests. Audit candidate score rank reversals before selecting a formula. | Freeze one formula before fresh-seed evaluation. Report all score components and measured coverage; do not define success as maximizing diversity or use this nine-run result to select the formula. |

### Changes explicitly not recommended

- Do **not** relax or adjust `gap_at_cut_in > 2.0 m`.
- Do **not** alter the 1.0 s critical-TTC, 2.0 s near-TTC, or 8.0 m distance thresholds to reduce the pilot's collision/violation counts.
- Do **not** select new weights based on the nine outcomes.
- Do **not** treat the 173/192 repeated collision callbacks as separate collision episodes.
- Do **not** reconstruct rejected parameters from the scalar feasibility gap.
- Do **not** change the V3 implementation, baseline algorithms, or any FINAL V3 artifacts.

## Recommended implementation and evaluation sequence

1. Make these changes only in a new `src/g2v_v4_1/` package and separate V4.1 configuration. Preserve the V4 pilot directory and its existing reports unchanged.
2. Freeze the outcome taxonomy, unchanged safety thresholds, candidate/retry budgets, score weights, and revised scoring-component definitions before any new results.
3. Add offline tests for incomplete maneuver handling, critical-label evidence support, prompt/retry improvement, ID ownership, complete rejection logging, score-component diagnostics, and unchanged feasibility gates.
4. Review offline score rank reversals on fixed synthetic fixtures; do not fit values to pilot outcomes.
5. If the offline implementation is sound, prepare a separate small actual CARLA/Ollama pilot on fresh seeds, with a fixed budget and append-only traces. Do not run that pilot as part of this audit.
6. Only consider a full six-method experiment after the independent pilot is reviewed and promising. Prespecify paired fresh seeds, equal budgets/conditions, full failure accounting, confidence intervals/effect sizes, and Holm correction.

## Final recommendation

**Implement this specific V4.1 development revision; do not keep V4 unchanged for final evaluation.** The strongest reason is the confirmed conflation of maneuver failure with ordinary safe/near-critical outcomes. The generation-trace and one-class criticality findings provide additional testable improvements. Keep all safety thresholds and frozen V3 untouched, and make no superiority claim. No source code or experiment was changed or run for this recommendation.

