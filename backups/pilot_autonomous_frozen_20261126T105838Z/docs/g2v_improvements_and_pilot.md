# G2V implementation changes and proposed pilot

## Scope and evidence preservation

This update changes the active six-method implementation only. It does not run CARLA or Ollama, edit prior result rows, or replace historical experiment configurations. The pre-change source checkpoint is in `../backups/g2v_prechange_20260219_01/`; historical raw and processed results remain in `../results/`.

The active comparison remains exactly `random`, `search_only`, `llm_only`, `scenic_dsl`, `chatscene`, and `proposed`. FGBM source and historical records are retained but are not registered by the active runner or analysis method list.

## Before and after

| Area | Before | Updated behavior |
|---|---|---|
| Spawn feasibility | Each run resolved a spawn opportunistically; failed pairs had little shared validation. | CARLA builds a common, deterministic spawn-pair pool from the configured map. It requires the configured adjacent driving lane, same travel direction, a continuous non-junction route long enough for the maximum configured maneuver, finite transforms, an NPC ahead of ego, and at least 2 m horizontal spawn separation. Each scenario revalidates its own route. Failures carry categories and diagnostic reasons. Immediately after construction, the pool ID and full fingerprint are atomically persisted in experiment metadata; a resumed run compares both before any actor spawning. |
| Proposed candidate generation | One LLM output was accepted or replaced by a single bounded mutation. | G2V requests up to three separately validated candidates, records each request/result incrementally, and ranks candidates using measured prior verification, guidance adherence, archive novelty, underrepresented-region score, and validity. When no eligible LLM proposal exists, it generates a bounded, reproducible set of distinct variations and ranks those. The selected candidate, all candidates, scores, and rationale are saved per attempt. |
| Feedback source | Feedback details and the source of each TTC observation were not consistently separated. | G2V records the prior scenario, actual verifier result, diagnosis, candidate-selection decision, and recent archive. Search-only receives only a restricted set of numeric verifier fields. Random, Independent LLM, Scenic-inspired DSL, and ChatScene-inspired do not receive G2V semantic feedback. Invalid or failed runs do not update G2V's completed-result feedback state. |
| Search-only | The baseline did not expose a distinct numeric search strategy. | Search-only uses seeded random initialization followed by bounded coordinate search. Its numeric objective uses collision, finite projected/cut-in TTC, minimum distance, and closing speed. Semantic diagnosis and LLM feedback are not supplied. |
| Novelty and coverage | Similarity and aggregate diversity did not consistently share one normalized parameter space. | Archive comparison, novelty, and analysis diversity use the same normalized four variable parameters: ego speed, NPC speed, initial distance, and cut-in time. Fixed simulation duration and descriptive metadata are excluded. Novelty is nearest-archive normalized L1 distance; coverage favors less-visited 4-bin parameter-space regions. Failed attempted configurations are archived as attempts, not as completed simulations. |
| TTC | TTC status could inherit a reason from a different TTC measure, and TTC used mismatched orientation axes. | Projected TTC uses the ego actor's actual forward/right axes, relative velocity in m/s, longitudinal gap, and the configured lateral corridor. The oriented-rectangle cut-in predictor remains a separate supplementary TTC measurement. Each has independent value/status/reason fields. Missing projected TTC remains missing; it is not replaced with zero or with the cut-in prediction. Safety diagnosis labels missing primary TTC as `UNKNOWN` unless an independent distance/closing-speed signal supports another diagnosis. |
| Attempt durability | A hard stop during an LLM request could leave no per-candidate trace. | LLM request traces are written as in-progress, validated, rejected, or deadline-exceeded; attempt JSON is atomically updated. Generation and CARLA failures remain in attempt logs and do not enter completed-result denominators. The improved pilot enforces attempt indices 0–4 in both the CLI and runner, checks archived attempt/event records before resume, skips terminal attempts, and recovers interrupted starts without allocating a sixth index. |

### Candidate objective

For each valid candidate the implementation computes a weighted sum:

`0.45 * novelty + 0.25 * underrepresented_region + 0.20 * guidance_adherence + 0.10 * measured_safety_relevance + 0.05 * validity`

The current coefficients are inherited from the project's improved-proposed configuration; the score is used for ranking, not presented as a safety probability. Measured safety relevance is based only on the previous valid CARLA verification. It combines collision evidence, the maximum severity of the two independently reported TTC measurements, minimum-distance severity, and closing-speed evidence, then weights this evidence by directed parameter movement and whether the chosen parameter contributes to the diagnosis. No candidate is described as safer until CARLA verifies it.

The feedback safety class and the primary critical-discovery metric continue to use projected TTC, collision, and existing thresholds. A finite cut-in-rectangle TTC is retained as a separate measurement and may influence G2V/search numeric feedback, but it does not fill a missing projected-TTC observation.

## Adaptation limitations

- **Scenic-inspired DSL:** a small project-specific grammar is serialized, parsed, and round-trip validated before the common scenario validator. This is not the Scenic language/compiler, a probabilistic-programming model, or an exact reproduction.
- **ChatScene-inspired:** explicit structured rules are attached to generated scenarios and influence the sampling constraint (including a closing-speed preference). This is not the original ChatScene knowledge graph, model, or training pipeline.
- **Spawn pool:** geometry and route feasibility are prechecked, but CARLA actor occupancy/blueprint spawn success can only be confirmed during actual actor spawning. Such failures remain runtime failures and are logged; a geometrically valid pair is not a guarantee of CARLA actor creation.
- **LLM reproducibility:** seeded samplers and bounded fallback selection are deterministic for the same inputs, but Ollama model output is not guaranteed deterministic.
- **Simulator validation:** route-pool behavior is covered by fake-map tests. This work has not demonstrated the updated pool on a running CARLA server; the pilot must be used to confirm map-specific behavior.

## New pilot configuration

Use the isolated [pilot YAML](../config/pilot_g2v_improved.yaml). It preserves the approved Town10HD_Opt map, CARLA time step, scenario bounds, 15-second duration, safety thresholds, Llama 3.1 8B, and six-method set. Pilot seeds are 9101–9103; seeds 9001–9003 and all historical experiment IDs are avoided.

- Target: 3 valid CARLA completions per method per seed.
- Attempt ceiling: 5 attempts per method per seed.
- The YAML `max_attempts_per_method_seed: 5` is a hard ceiling, not a default. A config whose `default_runs` or target exceeds it, a CLI `--runs`/`--target-completed` override above it, or a resume containing an attempt/event outside indices 0–4 is rejected before that method runs. Internal LLM retries are recorded within their current outer attempt and cannot allocate another attempt index.
- Planned valid completions: `6 methods * 3 seeds * 3 = 54`.
- Maximum attempt indices: `6 methods * 3 seeds * 5 = 90`.
- Each seed gets a distinct new experiment ID/output folder. Resume only that same ID, seed, and archived YAML.
- Do not launch until the user approves the pilot.

Example command for seed 9101; repeat with the matching seed and ID for 9102 and 9103:

```powershell
python scripts\run_experiment.py --method all --runs 5 --target-completed 3 --seed 9101 --experiment-role pilot --experiment-id g2v_improved_pilot_9101 --config config\pilot_g2v_improved.yaml
```

Resume the same seed only with `--resume` and exactly the same ID/config:

```powershell
python scripts\run_experiment.py --method all --runs 5 --target-completed 3 --seed 9101 --experiment-role pilot --experiment-id g2v_improved_pilot_9101 --config config\pilot_g2v_improved.yaml --resume
```

The output root for that seed is `results/raw/g2v_improved_pilot_9101`. The pilot is a feasibility and instrumentation check, not a basis for a confirmatory efficacy claim. Review pool consistency, failure categories, feedback traces, TTC missingness, and method isolation before considering any larger run.

### Spawn-pool resume guarantee

The pool fingerprint includes the normalized map name, configured route/distance limits, and ordered validated pair IDs/signatures; the pool ID is the SHA-256 prefix of its canonical JSON representation. The experiment runner writes the ID and fingerprint to `metadata.json` immediately after pool construction and before route resolution or actor spawning. Resume rejects a different ID or fingerprint at that same pre-spawn point. A crash before pool construction may leave no pool entry; once construction succeeds, the atomic metadata write occurs before the simulator proceeds.

### LLM timeout and retry budgets

All three LLM-based methods use the configured 120-second per-request timeout and `max_retries: 2` (at most three requests per outer attempt, including the initial request). Request timeouts are capped to the remaining method deadline, and a request timeout, exhausted retry set, or total-deadline failure is saved in the attempt trace and failure log; none can produce a completed simulation.

| Method | Maximum requests per outer attempt | Total generation deadline | Rationale |
|---|---:|---:|---|
| Independent LLM | 3 | 360 seconds | Preserves the existing maximum of three sequential requests, each with the existing 120-second request timeout. |
| Scenic-inspired DSL | 3 | 360 seconds | Uses the same existing LLM retry/request budget as Independent LLM; DSL parsing and validation are included in the runner's total elapsed-time check. |
| Proposed G2V | 3 candidates | 60 seconds | Preserves the existing candidate limit and G2V batch deadline; each Ollama request is capped by the remaining batch time. |

The G2V selection coefficients remain the intentional direct weighted-sum ranking coefficients; they are not normalized or changed by this enforcement update.

### Shared joint-kinematic feasibility and proposal budget

Before any CARLA actor spawning, all six methods apply the same strict joint constraint:

`initial_distance_m + ((npc_speed_kmh - ego_speed_kmh) / 3.6) * cut_in_time_s > 2.0`

Each outer method/seed attempt may produce at most three candidate proposals. Every proposal slot is recorded with its method, outer attempt index, candidate index, sampled parameters (when available), predicted gap, feasibility decision, and rejection reason. Generation errors consume a proposal slot and are persisted. Random, Search-only, Independent LLM, Scenic-inspired, and ChatScene-inspired select the earliest feasible proposal in generation order; Proposed G2V ranks only the feasible subset using its existing selection procedure. If no proposal is feasible, the outer attempt fails without calling CARLA. An accepted candidate can trigger at most one CARLA simulation, so candidate proposals do not create extra CARLA attempt indices or relax the configured attempt ceiling.

The three-proposal limit is shared across methods and is separate from LLM transport retries: a request/schema failure is retained in the trace and uses one candidate slot. The G2V semantic verification history remains exclusive to Proposed G2V; Search-only continues to receive only its existing restricted numeric verifier feedback.

## Approval gate

No pilot or full experiment was launched as part of this implementation work. The exact pilot configuration and commands above are proposals for review. CARLA execution, live Ollama/model availability, and map-specific spawn-pool yield remain unverified until an approved pilot is run.
