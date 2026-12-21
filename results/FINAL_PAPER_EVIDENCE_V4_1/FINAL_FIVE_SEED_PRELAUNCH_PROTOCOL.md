# Final Six-Method V4.1 Five-Seed Prelaunch Protocol

**Frozen on:** 2026-11-27

## Authoritative protocol

- Five newly selected, preregistered seeds: 9501, 9502, 9503, 9504, 9505.
- Six methods only: random, search_only, llm_only, scenic_dsl, chatscene, proposed.
- FGBM is excluded.
- Target: exactly 3 valid completed CARLA simulations per method per seed.
- Attempt ceiling: 12 per method per seed.
- Planned valid completed target: 90.
- Planned experiment coverage: 30 method/seed pairs.
- Execution: seed 9501 is the operational checkpoint; seeds 9502–9505 start only after its integrity is inspected.
- Resume: not used. Every new experiment ID is unique and append-only.

## Shared execution configuration

- CARLA: 0.9.15
- Map: Town10HD_Opt
- Fixed step: 0.05 s
- Ego: vehicle.tesla.model3
- NPC: vehicle.audi.tt
- Weather: clear
- Traffic density: low metadata label, no background traffic
- Ego lane: 1
- NPC lane: 2
- Duration: 15 s
- Ego speed: 20–60 km/h
- NPC speed: 15–60 km/h
- Initial distance: 5–40 m
- Cut-in time: 2–8 s
- TTC lateral corridor: 2.5 m
- Critical TTC: 1.0 s
- Near-critical TTC: 2.0 s
- Minimum center distance: 8.0 m

## Method authority

- Baseline methods: existing frozen implementations in `src/scenario/` and existing six-method runner in `src/experiments/runner.py`.
- Shared baseline configuration: `results/validation/carla_smoke_20261123T064443Z/full_experiment_config_review.yaml`.
- Proposed method: isolated G2V-V4.1 package `src/g2v_v4_1/` and `config/g2v_v4_1_development.yaml`.
- The proposed runner is the only proposed-method implementation used. The generic runner's existing `proposed` branch is not used for this final package.

## Completion definitions

A valid completed simulation requires:

1. A CARLA-completed run.
2. A verifier-valid result.
3. A deterministic, joint-kinematic-feasible scenario.

Generation, schema, feasibility, simulator, verification, incomplete-maneuver, and interruption outcomes remain recorded as attempts and do not count toward the valid target.

## Frozen seed and experiment IDs

| Seed | Baseline experiment ID | G2V-V4.1 experiment ID |
|---:|---|---|
| 9501 | final_six_method_seed_9501 | g2v_v4_1_final_seed_9501 |
| 9502 | final_six_method_seed_9502 | g2v_v4_1_final_seed_9502 |
| 9503 | final_six_method_seed_9503 | g2v_v4_1_final_seed_9503 |
| 9504 | final_six_method_seed_9504 | g2v_v4_1_final_seed_9504 |
| 9505 | final_six_method_seed_9505 | g2v_v4_1_final_seed_9505 |

## Runtime gate

- Complete offline test suite passed before launch.
- CARLA 0.9.15 server and Town10HD_Opt connectivity passed.
- Ollama API passed and `llama3.1:8b` is available.
- C: free disk space exceeded 480 GB at the prelaunch check.
- 9501–9505 had no existing seed or experiment-ID evidence before freeze.

## Stop conditions

Stop the remaining sequence for:

- a systemic result-loss or overwrite defect,
- a method-protocol mismatch,
- CARLA/Ollama unavailable or unstable,
- invalid seed/ID reuse,
- a verifier or scenario-feasibility discrepancy,
- unexplained valid-completion target mismatch,
- or evidence of data modification or corruption.
