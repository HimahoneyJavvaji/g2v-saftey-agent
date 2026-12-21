# G2V-V4 Pilot Generation Failure Analysis

## Summary and trace accounting

The source is the generation trace persisted in each completed attempt inside [`attempts.jsonl`](../g2v_v4_pilot/g2v_v4_pilot_20261127T024932Z/attempts.jsonl). No raw CARLA result or V4 source/config was changed.

| Trace accounting | Count |
|---|---:|
| Candidate indices/proposals started (27 attempts × candidate index) | 27 |
| Ollama responses / generation trace rows | 38 |
| Responses accepted by schema/config/feasibility | 19 |
| Responses rejected | 19 |
| Joint-feasibility rejections | 16 |
| Schema rejections | 3 |
| Candidate-level second-call retries (`retry_index=1`) | 11 |
| Rejected second-call responses | 9 |
| Accepted second-call responses | 2 |
| Outer attempts with at least one second call | 7 of 9 |
| Outer generation batches ultimately failed | 0 of 9 |

The prior pilot summary's `llm_retry_count: 19` counts rejected responses, not retry requests. There were 11 actual second-call requests: 27 initial responses plus 11 retry responses equals the 38 response records. Ten initial responses were rejected; those led to ten retries, and one additional retry request followed another candidate's first response, accounting for 11. Of the 11 retry responses, nine were rejected and two were accepted. The summary's `77.8%` attempt-level retry rate coincides with 7/9 attempts containing retries in this dataset, but its underlying counter counts rejected trace rows.

This distinction matters for reliability reporting. The raw traces support 19 rejected responses and 11 retry requests, not “19 retries.”

## All 19 rejected responses

The following reason strings and gap values are copied from the raw rejection trace. `i/r` is candidate index / retry index. Rejected response payloads are not included in the persisted record.

| Seed/attempt | i/r | Category | Recorded reason |
|---|---|---|---|
| 9401/0 | 0/0 | Schema | `scenario_id` must be a string; received integer `940100` |
| 9401/0 | 0/1 | Joint feasibility | Predicted gap `-0.833333 m` must be greater than `2.0 m` |
| 9401/1 | 0/0 | Joint feasibility | Predicted gap `-28.194444 m` must be greater than `2.0 m` |
| 9401/1 | 0/1 | Joint feasibility | Predicted gap `-44.666667 m` must be greater than `2.0 m` |
| 9401/1 | 1/0 | Joint feasibility | Predicted gap `-20.000000 m` must be greater than `2.0 m` |
| 9401/1 | 2/0 | Joint feasibility | Predicted gap `-8.000000 m` must be greater than `2.0 m` |
| 9401/1 | 2/1 | Joint feasibility | Predicted gap `-7.777778 m` must be greater than `2.0 m` |
| 9401/2 | 1/0 | Joint feasibility | Predicted gap `-8.055556 m` must be greater than `2.0 m` |
| 9401/2 | 1/1 | Joint feasibility | Predicted gap `-20.625000 m` must be greater than `2.0 m` |
| 9402/0 | 0/0 | Joint feasibility | Predicted gap `-5.833333 m` must be greater than `2.0 m` |
| 9402/0 | 0/1 | Joint feasibility | Predicted gap `-0.833333 m` must be greater than `2.0 m` |
| 9403/0 | 1/0 | Schema | `scenario_id` must be a string; received integer `1234` |
| 9403/0 | 1/1 | Schema | `scenario_id` must be a string; received integer `1` |
| 9403/0 | 2/0 | Joint feasibility | Predicted gap `-0.833333 m` must be greater than `2.0 m` |
| 9403/0 | 2/1 | Joint feasibility | Predicted gap `-0.833333 m` must be greater than `2.0 m` |
| 9403/1 | 1/0 | Joint feasibility | Predicted gap `-6.333333 m` must be greater than `2.0 m` |
| 9403/1 | 2/0 | Joint feasibility | Predicted gap `-12.333333 m` must be greater than `2.0 m` |
| 9403/2 | 0/0 | Joint feasibility | Predicted gap `-5.833333 m` must be greater than `2.0 m` |
| 9403/2 | 0/1 | Joint feasibility | Predicted gap `-2.222222 m` must be greater than `2.0 m` |

The 16 rejected feasibility gaps are all negative, from −44.666667 m to −0.833333 m, while acceptance requires a value strictly greater than +2.0 m. The traces establish the calculated failed gap for each response. They do **not** establish the corresponding speed, distance, and cut-in-time values.

### Why the rejected parameter patterns cannot be reported

For feasibility rejections, the persisted trace contains candidate index, retry index, category, exception type, and the calculated gap in a rejection message. It does not contain `raw_candidate_data`, the response object, or scenario parameters. For schema errors it preserves the bad `scenario_id` value but not the other fields. The pilot log therefore cannot support an exact rejected-parameter table or a causal split such as “primarily excessive ego speed” versus “insufficient initial distance.” Inferring those combinations by solving one scalar gap equation would be underdetermined and is not done here.

Accepted feasible proposals and selected scenarios are recorded; they cannot be used as substitutes for the missing rejected responses. The rejected parameter patterns are an evidence-retention gap, not recoverable raw data.

## What the failures say about generation

### Feasibility constraint awareness

The constructed prompt includes the configured scenario parameter space and the statement that a candidate failing the strict predicted gap `> 2.0 m` is rejected. It does **not** include the gap equation or a computed feasible-distance inequality. Despite this generic warning, all 16 feasibility rejection messages record negative predicted gaps, far from the accepted boundary.

The generator then reuses the same prompt on a candidate retry: the retry loop passes the same previous scenario, structured feedback, archive, seed, candidate index, and generic feasibility statement. It does not append the rejected gap or error to the next prompt. Thus a failed first proposal does not provide the LLM with a direct correction target for its retry. Two of 11 retries did recover to a schema- and-feasibility-passing candidate, but nine retry responses were rejected.

This supports a narrow finding: current wording and retry behavior did not prevent repeated infeasible responses in this pilot. It does not prove that the model ignored a particular instruction, since the prompt text was not logged and rejected response parameters were discarded.

### Schema failures

All three schema failures are the same metadata defect: the model returned numeric `scenario_id` values (`940100`, `1234`, `1`) while `CutInScenario` requires a string. The V4 generator subsequently replaces a valid response's scenario ID with a deterministic ID, so asking the LLM to invent this metadata creates avoidable rejection risk. The log shows one invalid ID followed by a feasibility failure on candidate 0 in 9401/0, and two invalid IDs on candidate 1 in 9403/0.

### Budget and reliability

All nine batches eventually produced at least one feasible proposal and all nine CARLA runs completed. This is good execution completion, but it required 38 model responses, 19 rejected responses, and a mean generation time of 58.94 seconds per selected attempt. `fallback_use_rate_pct` was zero. The data therefore shows substantial proposal-level churn without an observed outer-attempt generation failure in this small pilot.

## Minimal changes warranted for V4.1

These are recommendations only; no code or experiment was run for this audit.

1. **Keep the strict gate unchanged.** Continue applying the shared formula and `gap_at_cut_in > 2.0 m` after generation, mutation, fallback, selection, and immediately before CARLA. Do not repair a rejected result and count the same response as a success.
2. **Make feasibility guidance actionable.** Add the exact formula and inequality to the prompt, with a deterministic local pre-check of the returned values. For a retry, include the computed gap and the specific reason/value that failed, then request a new response. Keep the retry limit fixed initially; measure whether the acceptance rate changes.
3. **Remove LLM-generated identity metadata.** Generate `scenario_id` deterministically in the runner/parser and request only scenario parameters, or at minimum include an explicit string example and schema. Preserve typed validation for all actual scenario fields.
4. **Persist complete diagnostic evidence.** For every rejected response, record the parsed candidate object (or raw response where parsing fails), candidate index, retry index, prompt/config version or prompt hash, validation result, and exact feasibility calculation inputs and output. Preserve original failures; do not infer missing values.

### Required offline tests

- Boundary/property tests for the unchanged strict formula, including exact equality at 2.0 m.
- Prompt-construction test asserting the algebra, all bounds, and failed-gap detail are included in retry prompts while the first prompt omits unavailable rejection detail.
- Mock sequence test showing an infeasible first response is separately recorded and the retry response is newly generated, revalidated, and not treated as an automatic repair.
- Typed-ID tests proving the runner-generated identity is reproducible and invalid parameter fields remain rejected.
- Logging tests proving rejected raw values and reasons survive serialization, including malformed JSON where only raw response text is available.
- Retry-accounting tests distinguishing first-call rejection, second-call request, second-call rejection, and second-call acceptance.

### Independent evaluation

After implementation and offline tests, freeze the V4.1 prompt/parser policy. Evaluate on a fresh seed allocation not used in V3 or this V4 pilot, with the same model, simulator configuration, fixed attempt/candidate/retry budgets, and unchanged safety thresholds. Pre-register proposal acceptance rate, true second-call retry count, generation time, and all failure categories. Retain every response and attempt. Do not compare a modified prompt to the same nine outcomes as if they were an independent test, and do not claim performance improvement from the current pilot.

Related feedback/outcome and selection findings are in [`G2V_V4_FEEDBACK_EFFECTIVENESS_AUDIT.md`](./G2V_V4_FEEDBACK_EFFECTIVENESS_AUDIT.md); the overall revision decision is in [`G2V_V4_1_RECOMMENDATION.md`](./G2V_V4_1_RECOMMENDATION.md).

