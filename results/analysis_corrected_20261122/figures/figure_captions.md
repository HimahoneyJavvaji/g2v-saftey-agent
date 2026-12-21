# Figure captions

1. `critical_scenario_rate_pct`: Seed-level critical-scenario discovery rates with percentile-bootstrap 95% CIs.
2. `collision_rate_pct`: Seed-level collision rates; collision frequency describes scenario severity.
3. `mean_min_ttc_s`: Mean finite minimum projected TTC aggregated within seed; missing TTC is not imputed.
4. `mean_min_distance_m`: Mean per-run minimum ego-NPC center distance, aggregated within seed.
5. `redundancy_rate_pct`: Duplicate rate against each method's recent scenario history.
6. `parameter_space_diversity`: Mean pairwise normalized L1 distance over effective numeric parameters, within seed.
7. `parameter_space_coverage_pct`: Mean observed marginal min-to-max range as a percentage of the frozen range; not volume coverage.
8. `scenario_validity_rate_pct`: Valid completed scenarios divided by CARLA-completed simulations.
9. `carla_simulation_completion_rate_pct`: CARLA-completed scenarios divided by all attempt rows.
10. `simulation_completion_rate_pct`: Valid completed simulations divided by all attempt rows.
11. `average_generation_time_s`: Mean scenario generation/validation time per attempt.
12. `average_simulation_runtime_s`: Mean CARLA wall-clock duration per completed simulation.
13. `critical_discovery_across_seeds`: Critical scenario discovery rate for each independent master seed.
14. `overall_method_comparison`: Separate selected metrics; no composite method score is computed.
15. `feedback_guidance_adherence`: Guidance adherence among feedback-conditioned proposed/FGBM iterations; descriptive process metric.
16. `scenario_minimum_ttc`: Per-run minimum finite TTC distributions; scenarios are clustered within seed.
17. `scenario_minimum_distance`: Per-run minimum-distance distributions; scenarios are clustered within seed.
18. `safety_violation_rate_pct`: Seed-level safety violation rates under the frozen collision/TTC/distance rule.
19. `near_critical_rate_pct`: Verifier-defined near-critical scenario rates by method.
20. `llm_retry_rate_pct`: Attempts with one or more internal LLM retries, divided by method attempts.
21. `fallback_use_rate_pct`: FGBM deterministic fallback usage divided by method attempts; other method values are structurally zero.
