# G2V-V4 Feedback and Selection Effectiveness Audit

## Evidence and limits

This audit links the preserved pilot attempts, generation traces, ranked selection records, verifier outputs, and the V4 prompt/selection source. Raw data is in [`attempts.jsonl`](../g2v_v4_pilot/g2v_v4_pilot_20261127T024932Z/attempts.jsonl); prompt construction and scoring are in [`generation.py`](../../src/g2v_v4/generation.py), [`prompts.py`](../../src/llm/prompts.py), and [`selection.py`](../../src/g2v_v4/selection.py).

The pilot stores feedback, generated/accepted candidate records, rejected-response categories, candidate scores, and the selected scenario. It does **not** store the actual prompt bytes or raw rejected LLM responses. The code path passes the structured feedback to `scenario_prompt` as both its verification and diagnosis inputs and appends the serialized feedback JSON to the prompt, but the exact historical model inputs cannot be independently replayed from the raw log.

## Feedback through the six observed generation transitions

The next-scenario deltas below are relative to the preceding selected scenario in the same seed. Candidate count is the number of accepted feasible LLM proposals ranked in that next cycle; rejection counts are reported separately in the generation-failure audit.

| Feedback source → next attempt | Previous measured outcome and V4 label | Recommendation | Next selected parameters; guided delta | Ranked proposals | Selected score; critical-potential component |
|---|---|---|---|---:|---|
| 9401/0 → 9401/1 | Collision, TTC 1.103 s; `collision` | Increase initial distance | (40, 35, 30, 5); distance +5 m | 1 | 0.727; C=1.000 |
| 9401/1 → 9401/2 | No collision, TTC 3.039 s, distance 4.865 m; `near_critical` | Increase cut-in time | (42, 38, 20, 6); time +1 s | 2 | 0.541; C=0.438 |
| 9402/0 → 9402/1 | Collision, TTC 1.065 s; `collision` | Increase initial distance | (45, 55, 30, 5); distance +10 m | 3 | 0.769; C=1.000 |
| 9402/1 → 9402/2 | No collision, TTC 1.557 s, cut-in failed; `near_critical` | Increase cut-in time | (48, 48, 12, 7); time +2 s | 3 | 0.598; C=0.502 |
| 9403/0 → 9403/1 | Collision, TTC 1.042 s; `collision` | Increase initial distance | (42, 57, 30, 3); distance +5 m | 1 | 0.785; C=1.000 |
| 9403/1 → 9403/2 | No collision, TTC 2.550 s, cut-in failed; `too_safe` | Decrease initial distance | (48, 54, 22, 4.5); distance −8 m | 2 | 0.563; C=0.472 |

All six adjacent scenario transitions changed the recommended variable in the recommended direction. Other parameters also changed, sometimes substantially; for example, NPC speed changed by +20 km/h after collision 9402/0. The evidence supports *directional consistency* with the feedback. It does not isolate a causal feedback effect from ordinary LLM variation, because no no-feedback control was run and the exact prompts were not logged.

### A feedback-classification defect

Three simulations completed but the target cut-in maneuver did not: 9402/1, 9403/1, and 9403/2. Their verifier records still have `valid=true` and `simulation_completed=true`; lane transition and maneuver status are `failed` with the recorded reason “No unique compatible successor exists on the target lane.”

V4 feedback ignores `cut_in_completed`, `maneuver_status`, and `maneuver_failure_reason` when choosing its outcome. Consequently:

- 9403/1 was labelled `too_safe` and instructed to reduce initial distance, despite the intended cut-in not occurring.
- 9402/1 and 9403/2 were labelled `near_critical` based on finite TTC, also without a completed cut-in.

The measurements must remain in the record; they are not fabricated or invalidated. But the current outcome taxonomy confounds “no measured hazard in the target maneuver” with “target maneuver not executed.” A failed maneuver should be an explicit outcome, not evidence that the generator found a safe cut-in or a cut-in boundary.

There is a second terminology mismatch: `safety_verification_pass` is true for `near_critical` and `too_safe` feedback. The two non-collision distance violations in 9401/1 and 9401/2 therefore have `safety_verification_pass=true`, even though the V3-aligned combined safety-violation definition counts their distance below 8 m. The field currently behaves more like “no collision / no TTC-critical failure” than “all safety checks pass.”

## Ranked candidate components

The frozen formula is `S = 0.35C + 0.10D + 0.10R + 0.20N + 0.15F + 0.10G`: critical-scenario potential (`C`), batch diversity (`D`), region coverage (`R`), novelty (`N`), feedback alignment (`F`), and generation reliability (`G`). Values are rounded to three decimals here; selected rows are marked **selected**. Parameters follow `(ego, NPC, distance, cut-in time)`.

| Attempt | Candidate index | Parameters | S | C | D | R | N | F | G | Decision |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---|
| 9401/0 | 0 | (45, 30, 25, 4) | 0.665 | 0.500 | 0.146 | 1.000 | 1.000 | 0.500 | 1.000 | **Selected** |
| 9401/0 | 1 | (55, 45, 25, 4) | 0.665 | 0.500 | 0.146 | 1.000 | 1.000 | 0.500 | 1.000 | Tie; original order |
| 9401/1 | 0 | (40, 35, 30, 5) | 0.727 | 1.000 | 0.500 | 1.000 | 0.136 | 1.000 | 0.500 | **Selected** |
| 9401/2 | 0 | (42, 32, 27, 5.8) | 0.421 | 0.413 | 0.092 | 0.000 | 0.084 | 1.000 | 1.000 | Not selected |
| 9401/2 | 1 | (42, 38, 20, 6) | 0.541 | 0.438 | 0.092 | 1.000 | 0.142 | 1.000 | 1.000 | **Selected** |
| 9402/0 | 0 | (50, 35, 20, 4) | 0.664 | 0.500 | 0.136 | 1.000 | 1.000 | 0.500 | 1.000 | **Selected** |
| 9402/0 | 1 | (45, 30, 25, 5) | 0.664 | 0.500 | 0.136 | 1.000 | 1.000 | 0.500 | 1.000 | Tie; original order |
| 9402/1 | 0 | (42.5, 52.5, 15, 5) | 0.612 | 1.000 | 0.176 | 1.000 | 0.221 | 0.000 | 1.000 | Not selected |
| 9402/1 | 1 | (50, 35, 22, 4.5) | 0.629 | 1.000 | 0.218 | 0.000 | 0.035 | 1.000 | 1.000 | Not selected |
| 9402/1 | 2 | (45, 55, 30, 5) | 0.769 | 1.000 | 0.178 | 1.000 | 0.255 | 1.000 | 1.000 | **Selected** |
| 9402/2 | 0 | (45, 55, 25, 4.5) | 0.308 | 0.221 | 0.193 | 1.000 | 0.057 | 0.000 | 1.000 | Not selected |
| 9402/2 | 1 | (45, 50, 25, 7) | 0.514 | 0.348 | 0.127 | 1.000 | 0.147 | 1.000 | 1.000 | Not selected |
| 9402/2 | 2 | (48, 48, 12, 7) | 0.598 | 0.502 | 0.189 | 1.000 | 0.267 | 1.000 | 1.000 | **Selected** |
| 9403/0 | 0 | (45, 30, 25, 5) | 0.700 | 0.500 | 0.500 | 1.000 | 1.000 | 0.500 | 1.000 | **Selected** |
| 9403/1 | 0 | (42, 57, 30, 3) | 0.785 | 1.000 | 0.271 | 1.000 | 0.288 | 1.000 | 1.000 | **Selected** |
| 9403/1 | 1 | (52.5, 42, 30, 7) | 0.735 | 1.000 | 0.389 | 1.000 | 0.233 | 1.000 | 0.500 | Not selected |
| 9403/1 | 2 | (35, 50, 10, 3) | 0.607 | 1.000 | 0.344 | 1.000 | 0.364 | 0.000 | 0.500 | Not selected |
| 9403/2 | 0 | (48, 45, 22, 2.5) | 0.555 | 0.444 | 0.133 | 1.000 | 0.182 | 1.000 | 1.000 | Not selected |
| 9403/2 | 1 | (48, 54, 22, 4.5) | 0.563 | 0.472 | 0.133 | 1.000 | 0.174 | 1.000 | 1.000 | **Selected** |

## Does historical criticality meaningfully guide selection?

**It is wired into the score, but evidence from this pilot shows limited discrimination and no validated predictive value.**

- In each first attempt, history is empty; `C=0.5` for every candidate (neutral). No outcome-derived guidance can operate on those decisions.
- In each second attempt, the archive contains one prior collision and no contrasting label. Every candidate receives `C=1.0`. This is mathematically the same score for every candidate, so it cannot rank candidates by predicted criticality; the 35% weight adds a constant.
- Only the third attempt in each seed has two prior labels. `C` then varies between candidates (9401: 0.413–0.438; 9402: 0.221–0.502; 9403: 0.444–0.472), based on one collision and one non-collision result. This is too little evidence to establish calibration or predictive ability. There is no cross-seed memory; histories reset at each master seed.
- The 4-bin-per-variable region score partitions the four numeric parameters into 256 possible cells, but each seed has at most two prior observations. Consequently `R=1.0` for 17 of the 19 ranked candidates, and `R=0.0` for only two. This component is saturated and rarely discriminates.
- A two-candidate batch gives both candidates the same `D` because each has only the other candidate as its peer. The single-candidate batches use the neutral `D=0.5`. Neither case establishes broad exploration.
- The primary critical-potential label is collision or TTC `<1.0 s`, consistent with the V3 primary discovery definition. It does not model the separate `<8 m` distance-violation criterion; the two 9401 non-collision distance violations are labelled non-critical by `C`.
- Candidate-specific `G` does reflect retries (accepted on retry receives 0.5). In the pilot this component is auditable, but the aggregate report's “LLM retry count 19” is actually a count of rejected responses; the trace contains 11 second-call retry requests. See the generation analysis.
- Near-duplicate filtering did not reject any candidate. All nine selected scenarios are unique; no selection record has a duplicate rejection.

The directional feedback channel appears operational in the six observed transitions; the historical-risk estimator, region-coverage term, and target-maneuver outcome semantics are the weak points. A small pilot cannot say whether changing these components improves safety discovery.

## Conclusion

Do not describe V4 as a learned feedback loop or as having validated candidate criticality prediction. The evidence supports a narrower statement: structured measurements and a recommended direction were passed through the V4 code path, and the six next selected parameter vectors moved in the recommended direction. It also exposes a concrete maneuver-completion classification defect and a score component that saturates when only one historical class exists. The specific revision recommendation and tests are in [`G2V_V4_1_RECOMMENDATION.md`](./G2V_V4_1_RECOMMENDATION.md).

