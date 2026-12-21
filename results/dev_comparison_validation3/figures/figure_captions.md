# Figure captions

1. `critical_scenario_rate_pct`: Critical scenario discovery rate by method, averaged over independent seed-level rates; error bars are 95% seed-bootstrap intervals where estimable.
2. `collision_rate_pct`: Collision rate by method; collision frequency describes generated scenario severity, not stand-alone generator quality.
3. `mean_min_ttc_s`: Mean finite per-run minimum projected TTC by method; missing TTC measurements are not imputed.
4. `mean_min_distance_m`: Mean per-run minimum ego-NPC distance by method, in meters.
5. `redundancy_rate_pct`: Redundancy rate against each method's own recent history.
6. `parameter_space_diversity`: Mean pairwise normalized L1 distance over effective numeric scenario parameters; this is parameter-space diversity, not semantic diversity.
7. `scenario_validity_rate_pct`: Valid completed scenarios divided by CARLA-completed simulations.
8. `simulation_completion_rate_pct`: Valid completed simulations divided by attempt rows.
9. `average_generation_time_s`: Mean scenario generation/validation time per attempt, in seconds.
10. `average_simulation_runtime_s`: Mean CARLA wall-clock execution time per completed simulation, in seconds.
11. `critical_discovery_across_seeds`: Critical scenario discovery rate for each independent master seed and method.
12. `overall_method_comparison`: Four separate outcome panels; no composite method score is computed.
