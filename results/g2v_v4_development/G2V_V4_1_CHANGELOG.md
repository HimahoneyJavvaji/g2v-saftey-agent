# G2V-V4.1 Changelog

## Offline development revision

- Added the isolated `src/g2v_v4_1/` package and `config/g2v_v4_1_development.yaml`; V3, five baseline algorithms, V4 source/config, and existing experiment evidence were not modified.
- Added explicit maneuver status/completion and independent collision, critical-TTC, distance-violation, safety-pass, and feedback-outcome fields. Missing measurements remain unknown.
- Made critical-potential `C` neutral for empty or single-class evidence, excluded incomplete noncritical maneuvers from negative labels, retained collision/critical-TTC positives, and exposed label counts.
- Set region coverage `R` to neutral 0.5 under version `neutral_v1`; preserved existing novelty, batch diversity, and all six score weights.
- Added feasibility-aware first/retry prompts, deterministic internal scenario IDs, per-response raw/parsed/rejection diagnostics, and accurate retry/request counters.
- Added strict validation at generation, mutation/fallback, selection, and immediate simulator handoff.
- Added comprehensive offline V4.1 tests and implementation, test, and integrity reports.
- No CARLA simulation, Ollama generation, pilot, or full comparison was run.
