# Pilot 9111 Failure Root-Cause Report

**Experiment:** `g2v_spawn_pool_v2_9111`  
**Audit date:** 2026-11-26  
**Scope:** Read-only analysis of the preserved experiment, current pilot configuration, and relevant source. No source/configuration or experiment output was changed. No CARLA simulation was launched and Ollama was not contacted.

## Executive findings

The 9111 directory contains 13 valid CARLA-completed result rows, 24 finalized attempts, and one interrupted Proposed G2V generation attempt. The 24 finalized attempts comprise 13 completed simulations and 11 failures. Of the 11 failures:

- **Nine** were rejected before actor spawning by the scenario-specific cut-in gap check. All nine scenarios were within the configured individual parameter bounds, but requested ego speed, NPC speed, initial gap, and cut-in time combined to predict an NPC/ego gap at cut-in at or below the required 2 m.
- **Two** were `TypeError: 'NoneType' object is not subscriptable` in the simulation stage. The most direct matching defect in source is unconditional indexing of an optional target-lane key at `simulator.py` lines 999–1000 after code can set that key to `None` at lines 719–740. The stored failure files omit Python tracebacks, so this is a high-confidence source-level match, not a line-proven runtime traceback for each of the two attempts.

The nine feasibility failures are **not caused by the four-pair map pool, route continuity, or spawn-pair selection**: their persisted diagnostic stage is `scenario_parameters`, before route checks or actor spawning. The four pairs cover the configured maximum route corridor, but—as intended for physically plausible traffic—not every Cartesian combination of the configured scalar parameter bounds is feasible.

The five-attempt/three-completion target was not realistic for the Independent LLM and Scenic-inspired methods at their observed 9111 completion rates. This conclusion is descriptive and highly uncertain because it is based on one seed and very few attempts.

## 1. All nine `scenario_spawn_pair_infeasible` failures

The archived diagnostics report `validation_stage: scenario_parameters` for every row. The resolver computes:

`gap_at_cut_in = initial_distance_m + (npc_speed_kmh - ego_speed_kmh) / 3.6 * cut_in_time_s`

and rejects when `gap_at_cut_in <= 2.0 m`. Every failed scenario had `ego_speed > npc_speed`, so the ego was closing on the NPC. The requested initial gaps were all within `[5, 40] m`; the failures are due to the predicted closing before cut-in, not inadequate spawn separation at time zero.

| Method / attempt | Ego / NPC speed (km/h) | Initial gap (m) | Cut-in time (s) | Ego closing speed (m/s) | Predicted gap at cut-in (m) | Selected pair |
|---|---:|---:|---:|---:|---:|---|
| Independent LLM / 0 | 45 / 30 | 10 | 5 | 4.167 | -10.833 | `spawn-05496421ba6ce0d3` |
| Independent LLM / 1 | 45 / 25 | 20 | 5 | 5.556 | -7.778 | `spawn-6687f968caae30eb` |
| Independent LLM / 3 | 50 / 30 | 20 | 5 | 5.556 | -7.778 | `spawn-05496421ba6ce0d3` |
| Independent LLM / 4 | 45 / 30 | 15 | 4 | 4.167 | -1.667 | `spawn-05496421ba6ce0d3` |
| Scenic-inspired DSL / 1 | 45 / 30 | 20 | 5 | 4.167 | -0.833 | `spawn-6687f968caae30eb` |
| Scenic-inspired DSL / 2 | 50 / 40 | 10 | 5 | 2.778 | -3.889 | `spawn-6687f968caae30eb` |
| Scenic-inspired DSL / 3 | 45 / 30 | 15 | 5 | 4.167 | -5.833 | `spawn-05496421ba6ce0d3` |
| ChatScene-inspired / 2 | 56.887 / 42.653 | 7.923 | 5.012 | 3.954 | -11.895 | `spawn-6687f968caae30eb` |
| Proposed G2V / 0 | 50 / 30 | 25 | 5 | 5.556 | -2.778 | `spawn-05496421ba6ce0d3` |

Values and pair IDs above come from the failure JSON diagnostics. Each rejected gap is below the 2 m threshold, often negative. These attempts therefore do **not** show that actors failed to spawn: the exception was raised by the parameter feasibility gate before `spawn_vehicle` is called.

### Classification

| Candidate cause | Finding |
|---|---|
| Scenario parameter sampling | **Primary cause.** The generators produced values inside each scalar bound but did not enforce the cross-parameter kinematic constraint before accepting the scenario. |
| Initial ego/NPC spacing | **Not a spawn-time separation violation.** All nine initial distances are at least 7.923 m; the pool's minimum spawn separation is 2 m. The selected initial distance is nevertheless too small relative to speed differential and time in these combinations. |
| Predicted cut-in gap | **Immediate rejection condition.** All nine gaps are `<= 2 m`, at the resolver's first parameter-validation stage. |
| Vehicle speed / closing speed | **Contributing parameters.** The ego is 2.778–5.556 m/s faster than the NPC across these cases, causing the initial gap to close before cut-in under the configured target-speed model. |
| Route geometry | **Not implicated in these nine.** Route validation follows the parameter check and was not reached. |
| Spawn-pair selection | **Not causal.** The gap formula does not depend on pair ID. Two of four pairs were selected in these attempts, and both are validated candidates in the archived pool. |
| Incorrect arithmetic | **No arithmetic/sign error found.** For same-direction vehicles, relative longitudinal gap under constant target speeds is initial gap plus `(NPC speed - ego speed) × time`. The implementation uses this sign and converts km/h to m/s. The calculation is a constant-speed preflight estimate, not a measurement of CARLA acceleration dynamics. |

The exact implementation is [resolve_spawn_pair](./src/carla_sim/vehicles.py#L705), particularly the formula and `<= MIN_SPAWN_SEPARATION_M` rejection at lines 742–755. The simulator selects a deterministic pair before calling it at [simulator.py](./src/carla_sim/simulator.py#L429), but selection does not enter the gap calculation.

### Why generators produced these combinations

- [RandomGenerator](./src/scenario/random_generator.py#L15) samples each numeric field independently over its configured interval.
- [CutInScenario](./src/scenario/schema.py#L12) validates individual bounds and cut-in-before-end timing, but has no cross-field predicted-gap rule.
- The [LLM generator](./src/scenario/llm_generator.py#L185) applies that schema/bounds validation, not the physical gap constraint. Its prompt enumerates the scalar bounds.
- [ScenicDslGenerator](./src/scenario/scenic_dsl_generator.py#L25) starts from the same random candidate and round-trips the values through its constrained inspired DSL; its validation checks configured bounds.
- [ChatSceneInspiredGenerator](./src/scenario/chatscene_generator.py#L40) constrains `npc_speed <= ego_speed`, but does not scale the allowed speed difference by initial gap and cut-in time. Its explicit knowledge rules cover closing speed, time bounds, and initial-gap bounds, not whether the NPC remains ahead at cut-in.
- Search-only initializes from the random sampler and then changes one coordinate at a time; it does not add the gap constraint.
- Proposed G2V uses the same scenario bounds and its candidate validity checks do not enforce this kinematic relation.

Thus, this is a gap between the rectangular per-parameter bounds and a physically feasible **joint** parameter region. It is not evidence that the frozen univariate bounds themselves are wrong.

## 2. Both `NoneType` CARLA execution failures

The affected records are:

| Method / attempt | Run seed | Scenario values: ego, NPC, gap, cut-in time | Nominal gap at cut-in | Recorded exception |
|---|---:|---|---:|---|
| Random / 1 | 1210477431 | 28.509, 58.759 km/h; 31.671 m; 2.152 s | About 49.7 m | `TypeError: 'NoneType' object is not subscriptable` |
| ChatScene-inspired / 0 | 2048776876 | 54.324, 54.006 km/h; 16.297 m; 6.472 s | About 15.726 m | `TypeError: 'NoneType' object is not subscriptable` |

Both nominal gaps exceed 2 m, so these failures are not the nine preflight-rejected cases. The run-seed modulo the archived sorted four-pair list implies pair IDs `spawn-6687f968caae30eb` and `spawn-05496421ba6ce0d3`, respectively. Those IDs are derived from deterministic selection; the TypeError records themselves did not preserve the selected pair ID.

### Best-supported source root cause

During each simulation tick, [simulator.py](./src/carla_sim/simulator.py#L719) initializes `target_waypoint` to `None`. It remains `None` when the longitudinal center gap is not positive, or when `waypoint_ahead(...)` raises a `RuntimeError` caught at lines 722–728. The code then deliberately assigns `npc_target_lane_key = None` when no target waypoint exists at lines 729–733. However, the sample dictionary later indexes that optional value unconditionally:

- `npc_target_lane_key[0]` at [simulator.py](./src/carla_sim/simulator.py#L999)
- `npc_target_lane_key[1]` at line 1000

This is a direct source path to the exact recorded exception. It is the strongest root-cause match for both runtime failures. It does not depend on method identity and is reachable for any method if per-tick target-lane resolution fails.

**Evidence limitation:** the persisted JSON contains `exception_type: TypeError` and the error string, but no traceback or offending tick/sample. The runner persists those fields at [runner.py](./src/experiments/runner.py#L1418); `LOGGER.exception` emits a traceback to the logger, but that traceback is not included in the attempt JSON. Consequently, the saved evidence cannot prove that each exception occurred on line 999 or 1000 rather than another nullable subscript. The candidate path above is a high-confidence code defect matching the error, not a captured traceback. The failures were recorded at stage `simulation`; the source path is in the simulation sampling loop after actor spawn calls, but the records do not independently certify which actor spawns succeeded.

## 3. Method distribution and completion budget

| Method | Finalized attempts | Valid CARLA completions | Completion / finalized attempts | Failure breakdown |
|---|---:|---:|---:|---|
| Random | 4 | 3 | 75% | 1 CARLA `TypeError` |
| Search-only | 3 | 3 | 100% | None observed |
| Independent LLM | 5 | 1 | 20% | 4 gap rejections |
| Scenic-inspired DSL | 5 | 2 | 40% | 3 gap rejections |
| ChatScene-inspired | 5 | 3 | 60% | 1 gap rejection; 1 CARLA `TypeError` |
| Proposed G2V | 2 | 1 | 50% of finalized attempts | 1 gap rejection; attempt 2 was started but interrupted during generation |

The gap failures are concentrated in Independent LLM and Scenic-inspired DSL, with one each in ChatScene-inspired and Proposed G2V. No such failure was observed for Random or Search-only in this small sample. The two runtime errors occurred in Random and ChatScene-inspired. All six methods did produce at least one valid completed simulation, but success rates varied substantially.

Across finalized attempts, 13/24 (54.2%) produced valid completed CARLA results, 9/24 (37.5%) were gap rejections, and 2/24 (8.3%) were runtime errors. Including the unfinished started attempt gives 13/25 completed so far; it must not be called a completion or an observed terminal failure.

For a simple illustrative calculation only, suppose each attempt independently succeeds with the observed method completion fraction `p`. The probability of at least three successes in five attempts is `sum(C(5,k) p^k (1-p)^(5-k), k=3..5)`:

| Method | Observed `p` | Illustrative chance of at least 3 completions in 5 |
|---|---:|---:|
| Random | 0.75 | 89.6% |
| Search-only | 1.00 | 100% (not a reliable estimate from 3 attempts) |
| Independent LLM | 0.20 | 5.8% |
| Scenic-inspired DSL | 0.40 | 31.7% |
| ChatScene-inspired | 0.60 | 68.3% |
| Proposed G2V | 0.50 of two finalized attempts | 50.0%; one additional started attempt remains unresolved |

Under the same naïve model, a 90% chance of reaching three completions would take about **25 attempts at p=0.20** and **12 attempts at p=0.40**. These figures are not a validated budget recommendation: the rates come from one seed, the sample is tiny, methods differ, Proposed is adaptive, and the methods share deterministic run seeds. The table shows why the present five-attempt cap was inadequate for the observed LLM and Scenic-inspired rates; it cannot establish the true rates after correcting generation feasibility.

## 4. Spawn-pool and full-range assessment

The archived pool fingerprint is `ebfd6786fd22c391`, with four directed pairs and a validated corridor of 173.333 m per pair. Its bounds are a 40 m maximum initial gap plus 133.333 m maximum travel at 60 km/h for 8 seconds. The pool builder validates continuous non-junction routes over that corridor. The nine failures stopped before route validation, so none demonstrates a short route or a bad pair.

**The four pairs support route checks across the full configured individual bounds, but the full Cartesian product of speed, gap, and time bounds is not physically feasible.** For example, `d=5 m`, ego `60 km/h`, NPC `15 km/h`, and `t=8 s` imply `gap_at_cut_in = -95 m`. At `d=40 m`, `t=8 s`, the ego must be **strictly less than 17.1 km/h faster** than the NPC under the constant-speed model to retain more than 2 m. These constraints are independent of which validated pair is selected.

The failure records use only two of the four IDs, but a pair cannot repair a negative longitudinal gap. The valid pool is small and spans only two physical corridors, which limits location diversity; this is a separate limitation from the nine parameter rejections.

## 5. Smallest scientifically justified correction

No safety threshold, lane-direction rule, route-continuity check, TTC/collision rule, univariate parameter bound, or validity definition should be weakened.

Two narrow follow-ups are justified before another pilot:

1. **Fix and test the optional target-lane access.** At sample serialization, preserve null target-lane IDs as null (with an explicit target-resolution status) rather than indexing `None`. Do not invent a lane identity or mark lane entry as successful. Continue to retain the independent collision/TTC/distance observations and existing validity rules. Add a deterministic unit test for an unresolved target waypoint. Also persist traceback text for future attempt failures so runtime attribution is verifiable.
2. **Apply the same joint kinematic feasibility constraint before CARLA to all six methods.** Use the existing exact criterion `d + (v_npc - v_ego) * t > 2 m`, with speeds converted to m/s. Keep the existing per-field bounds and thresholds. Candidate rejections/resampling must be durable and bounded, and the same feasibility rule and proposal budget policy must apply to Random, Search-only, Independent LLM, Scenic-inspired DSL, ChatScene-inspired, and Proposed G2V. Do not give the baselines G2V's verification-derived semantic feedback. Because conditioning changes the sampled joint distribution, document and freeze it before collecting replacement pilot data.

The gap formula itself should not be relaxed on the basis of these records. It uses requested target speeds, so it remains a simplified constant-speed check; the nine rejected scenarios have no CARLA measurements with which to validate an acceleration-aware alternative.

## 6. Recommended recovery plan and next steps

1. Keep `results/raw/g2v_spawn_pool_v2_9111/` immutable and classify it as a **partial engineering/feasibility pilot**, not a completed six-method pilot. Do not resume it: two methods have exhausted their attempt indices below target, and the remaining Proposed attempt is an interrupted LLM generation.
2. Review and approve the two narrowly scoped corrections above. No source or configuration change has been made in this audit.
3. Before any run, add focused tests for the null target-lane path, the exact 2 m boundary, kinematic feasibility across all method generators, rejection logging, and unchanged method feedback isolation. Run offline tests and Python compilation.
4. Freeze a revised configuration and attempt policy before launch. The five-attempt/three-completion combination does not fit the observed Independent LLM and Scenic-inspired rates. Use a separate, preregistered calibration stage to re-estimate completion rates after the shared feasibility constraint; do not treat the naïve 12/25-attempt calculations above as final estimates.
5. If a replacement **three-seed** pilot is still required, use new experiment IDs and a fresh, explicitly approved seed allocation. Preserve 9111 as partial evidence; do not restart it under the same ID or count it as a completed seed. Seeds 9112 and 9113 remain unlaunched; adding a replacement seed beyond the configured pilot range requires a reviewed configuration update.
6. Only after code, configuration, and recovery plan review should a new pilot be launched. No CARLA or Ollama command is supplied as immediately executable in this report.

**No source/configuration files or experiment outputs were changed for this investigation. No simulation was run, no experiment was resumed, and seeds 9112–9113 were not launched.**
