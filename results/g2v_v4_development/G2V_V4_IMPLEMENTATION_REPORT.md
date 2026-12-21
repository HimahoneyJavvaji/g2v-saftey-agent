# G2V-V4 Implementation Report

## Status and scope

G2V-V4 is implemented as an isolated development package. The V3 Proposed implementation, all five baselines, existing experiment runners, FINAL V3 configuration, and FINAL V3 records were not edited. No CARLA experiment has been run by the implementation or test suite.

The Phase 1 findings remain in [`G2V_V4_BASELINE_DIAGNOSIS.md`](./G2V_V4_BASELINE_DIAGNOSIS.md). This report records the concrete implementation and frozen pre-pilot policy.

## Implemented behavior

### Structured verification feedback

`src/g2v_v4/feedback.py` converts the verifier result and the exact scenario parameters into a serializable record containing collision, minimum TTC, TTC status and reason, minimum distance, closing speed, verification validity, failure/invalidity reason, and the parameter vector. Missing or non-finite TTC is retained as unavailable; it is never replaced with zero.

The deterministic outcome labels are:

| Outcome | Rule | Guidance |
|---|---|---|
| `invalid` | Simulation incomplete or verifier marks the result invalid | Do not infer safety from the run; novelty-only generation |
| `collision` | Valid completed run records a collision | Increase initial distance by a bounded step |
| `critical_ttc` | Valid completed, no collision, finite TTC below 1.0 s | Increase initial distance to probe the critical boundary |
| `near_critical` | TTC below 2.0 s or minimum distance below 8.0 m, but not already critical | Increase cut-in time by a bounded orthogonal step |
| `too_safe` | Finite TTC is at least 2.0 s and no collision | Modestly decrease initial distance, subject to strict feasibility |
| `unknown_ttc` | TTC is unavailable or invalid, without an otherwise measured collision | Do not label the run safe; use novelty-only guidance |

These are frozen V3 safety thresholds, not values chosen from V4 pilot outcomes. The feedback object, explanation, and parameters are serialized into the next LLM prompt.

### Bounded adaptation and feasibility

`src/g2v_v4/adaptation.py` uses one recommended parameter and direction with outcome-specific fractions of that parameter's configured range. It tries a bounded deterministic step sequence and records candidates rejected by the schema or hard feasibility gate. It never silently repairs an invalid mutation.

`src/g2v_v4/validation.py` is the shared V4 gate for generated, mutated, fallback, selected, and immediately pre-CARLA candidates. It checks configured numeric bounds and categorical/lane constraints and then calls the existing common feasibility calculation:

`gap_at_cut_in = initial_distance_m + ((npc_speed_kmh - ego_speed_kmh) / 3.6) * cut_in_time_s`

Acceptance requires `gap_at_cut_in > 2.0 m`; equality is rejected. Rejections retain the reason and predicted gap.

### Candidate scoring

`src/g2v_v4/selection.py` rejects infeasible, out-of-configuration, and near-duplicate candidates before scoring. The six frozen score components are each normalized to `[0, 1]`:

- `C` — critical-scenario potential: inverse-distance-weighted critical labels among up to five nearest valid completed outcomes; an archive with no usable outcomes receives neutral `0.5`.
- `D` — average normalized L1 distance to other eligible candidates in the current proposal batch; a one-candidate batch receives neutral `0.5`, since diversity cannot be estimated from a singleton.
- `R` — underrepresented four-dimensional region score using four bins per normalized variable; empty history has no occupied regions.
- `N` — nearest-history normalized L1 novelty, clipped to `[0, 1]`; an empty archive returns `1.0` because no prior evaluated scenario is a repeat.
- `F` — alignment with the structured recommendation; no recommendation is neutral `0.5`.
- `G` — generation reliability, `1 / (1 + rejected attempts before acceptance)` for that proposal.

The selection formula is:

`S = 0.35*C + 0.10*D + 0.10*R + 0.20*N + 0.15*F + 0.10*G`

The weights are nonnegative, sum to exactly 1.0, are checked when the pilot configuration loads, and are not changed based on pilot or FINAL V3 outcomes. Feasibility is a hard eligibility gate, not a compensating score. Ties resolve by original candidate order.

`src/g2v_v4/diversity.py` fingerprints the four effective numeric parameters (ego speed, NPC speed, initial distance, cut-in time) using canonical normalized values. Similarity is normalized L1 distance (mean absolute normalized coordinate difference); a distance `<= 0.005` is a repeat. Scenario IDs, fixed duration, and descriptive metadata do not change the fingerprint.

If all LLM candidates are duplicates, the pilot runner may try bounded mutations from the previous scenario. Each fallback is separately logged and passes the same gate again. If there is no feasible novel fallback, the attempt is recorded as a failure. Failed LLM generation is not converted into a successful fallback attempt.

### Generation reliability and audit trail

`src/g2v_v4/generation.py` requests at most three candidates per attempt, allows one retry per candidate, applies a 360-second total batch deadline, and caps each request at the remaining deadline or the configured Ollama timeout. It validates strict JSON/object shape, `CutInScenario`, configured bounds and categories, and shared feasibility. Each rejection has a retry index, type, category, and reason. JSON parse, schema/configuration, joint feasibility, timeout, and general request/generation failures remain distinct.

Accepted scenario IDs are deterministic hashes of the run seed, proposal index, retry number, and effective numeric parameters. The seed is also included in the prompt. Scoring, fingerprinting, mutation generation, and tie-breaking are deterministic for the same candidate set and history. Ollama sampling is not forced deterministic by the existing client; therefore identical seeds do not guarantee identical LLM proposals.

The pilot runner writes a flushed JSONL event for attempt start and every generation retry, then records candidate selection, fallback rejection/acceptance, feasibility decisions, complete CARLA samples, verifier output, and structured feedback. Generation, simulation, and invalid-completion failures remain in the attempt denominator.

## Frozen pilot configuration

The separate [`config/g2v_v4_pilot.yaml`](../../config/g2v_v4_pilot.yaml) uses Town10HD_Opt, CARLA 0.9.15 settings, Tesla Model 3/Audi TT blueprints, Llama 3.1 8B through Ollama, the existing scenario bounds, and the same safety thresholds as the referenced FINAL V3 configuration.

The pilot is capped at three seeds and three attempts per seed. The preselected master seeds are `9401`, `9402`, and `9403`; they were checked against existing `results/raw/**/attempts.csv` records and no matching prior attempts were found. They do not overlap the frozen FINAL V3 allocation 4301–4330 or the separate failed engineering pilot allocation 9101–9103. The pilot run seed for attempt `i` is `master_seed * 100 + i`.

The score weights, thresholds, retries, proposal cap, seed set, and budget are configured before pilot execution. No result-based retuning is planned.

## Modified and added source/test files

- Added `src/g2v_v4/__init__.py`
- Added `src/g2v_v4/adaptation.py`
- Added `src/g2v_v4/diversity.py`
- Added `src/g2v_v4/feedback.py`
- Added `src/g2v_v4/generation.py`
- Added `src/g2v_v4/selection.py`
- Added `src/g2v_v4/validation.py`
- Added `scripts/run_g2v_v4_pilot.py`
- Added `config/g2v_v4_pilot.yaml`
- Added `tests/test_g2v_v4.py`

No existing V3 or baseline source, configuration, result, or report file was intentionally modified.

## Integrity and limitations

The pre-development FINAL V3 checksum inventory is [`integrity/final_v3_integrity_before.json`](./integrity/final_v3_integrity_before.json), covering 2,213 V3 evidence files. The post-development comparison is recorded in [`integrity/final_v3_integrity_verification.json`](./integrity/final_v3_integrity_verification.json): all 2,213 files are present and match their baseline lengths and SHA-256 values. A second check after the actual pilot is recorded in [`integrity/final_v3_integrity_after_pilot_verification.json`](./integrity/final_v3_integrity_after_pilot_verification.json), with the same unchanged result. The preserved backup comparison also confirms that all 109 backed-up live source files match, as recorded in [`integrity/final_v3_source_integrity_verification.json`](./integrity/final_v3_source_integrity_verification.json).

The separately preserved V3 prelaunch backup and manifest are documented in [`FINAL_V3_INTEGRITY_REPORT.md`](../../FINAL_V3_INTEGRITY_REPORT.md). The V4 verification independently checked all 311 files listed in that backup's manifest and confirmed its recorded manifest SHA-256. The prior report text says 310 entries, while the actual manifest contains 311; this count discrepancy is recorded without altering the frozen report or backup.

A passing offline test suite does not establish a safety improvement or simulator validity.
