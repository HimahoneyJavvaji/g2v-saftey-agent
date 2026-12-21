# Proposed Method Improvements

Date: 2026-10-30

## Preserved implementation

Before the edits, the source files for the generator, diagnosis, prompt, and runner were copied to `backups/proposed_method_pre_improvement_20261030/`. The workspace has no Git repository, so this directory is the preserved pre-improvement source snapshot.

## Changes made

1. **Canonical scenario identity:** `LLMGenerator` replaces model-supplied IDs with UUIDs after validation. The model ID is no longer treated as a unique key. Retry and attempt counts are exposed for each generation call.
2. **Measured closing speed:** CARLA samples now include projected longitudinal closing speed. `SafetyResult` aggregates the maximum, and computes a clearly labeled reaction-distance estimate from measured ego speed at the minimum finite TTC. The estimate is not a full braking-distance or stopping-distance model.
3. **Metric-directed diagnosis:** the diagnosis records measured collision state, minimum TTC, minimum gap, maximum closing speed, and reaction-distance estimate. It selects a bounded mutation parameter/direction using these values and the prior requested scenario. Collision, low-TTC, proximity, and high-closing-speed feedback have distinct reasoning.
4. **Prompt grounding:** the proposed LLM prompt explicitly treats CARLA measurements as authoritative, follows the structured dimension/direction, and prohibits replacing measurements with guessed outcomes.
5. **Feedback traceability:** each proposed/FGBM result JSON stores the prior scenario, verification, diagnosis, and mutation guidance actually supplied. Per-tick CARLA measurements are saved so safety values can be independently recomputed.
6. **Speed tracking:** the prior Traffic Manager setup failed when the map reported no positive speed limit. Both vehicles now use a shared deterministic waypoint-following longitudinal controller with bounded throttle/brake commands. A real CARLA trace after controller tuning had requested speeds 43.39/52.88 km/h, full-run means 39.56/42.77 km/h, and final-20-tick means 43.03/52.54 km/h. This is development evidence only.
7. **Restart safety:** each attempt writes a durable start event; result and attempt rows are appended after execution; interrupted starts are finalized as interrupted on resume; completed attempts are skipped; latest scenario and verification restore the closed-loop state. Resume verifies the archived config and master seed.
8. **Fair completed-simulation budget:** the runner can stop after a target number of valid completed simulations, within a common maximum-attempt count for every method.

## Development validation (not final evaluation)

- Unit tests for measured feedback, canonical IDs, retry counts, restart recovery, and metric definitions pass.
- A live proposed-method development run completed two CARLA simulations. Its second record contains 240 per-tick samples from the first simulation and the actual prior verification and diagnosis. The diagnosis selected `initial_distance_m: increase` after observing a 4.00 m minimum gap and 18.56 m/s maximum closing speed. The prior TTC was unavailable because the vehicles did not enter the configured lateral TTC corridor; collision and distance measurements remained available.
- A previous two-run-per-method development batch and earlier pilot batches are preserved in their original experiment folders. They are not final-seed results.
- Five-method development runs use seed 9001; proposed feedback trace development uses seed 9002; speed-control checks use seed 8001. None of these are final evaluation seeds.

## Limitations and safeguards

- A single small development run does not establish that the proposed method is superior.
- Ollama sampling is not deterministic from the project seed alone. Generated scenario JSON and all prompts' relevant measured feedback are saved for audit, but exact regeneration of a model response is not guaranteed.
- The reaction-distance estimate is `measured ego speed at minimum TTC × minimum TTC`; it excludes braking dynamics and should not be described as stopping distance.
- Traffic density remains a fixed metadata label; no background traffic population is spawned. Weather is set to CARLA `ClearNoon` for all final scenarios.
- The final seeds are reserved for evaluation. No final evaluation outcomes were available during these changes.
