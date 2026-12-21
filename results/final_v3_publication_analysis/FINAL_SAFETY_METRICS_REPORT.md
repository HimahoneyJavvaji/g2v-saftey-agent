
## Missing or unavailable metrics

- TTC missingness is reported explicitly and never imputed.
- Minimum projected TTC and cut-in TTC are available only when raw samples support them.
- Collision episode grouping has no preregistered episode rule and is not reported.
- Real-world vehicle safety or collision avoidance is not inferred from scenario-discovery metrics.

# Final safety metrics report

| method | critical_scenarios | critical_scenario_discovery_rate_pct | collision_count | collision_rate_pct | collision_free_completion_rate_pct | finite_ttc_count | ttc_missing_count | mean_min_ttc_s | median_min_ttc_s | sd_min_ttc_s | mean_min_distance_m | median_min_distance_m | sd_min_distance_m | mean_projected_ttc_s | finite_projected_ttc_count | mean_cut_in_ttc_s | median_cut_in_ttc_s | finite_cut_in_ttc_count | mean_max_closing_speed_mps | sd_max_closing_speed_mps | mean_reaction_distance_m | sd_reaction_distance_m | mean_min_bounding_box_clearance_m | finite_bounding_box_clearance_count | feasibility_violation_count | feasibility_violation_rate_pct | unsafe_or_critical_detection_count | unsafe_or_critical_detection_rate_pct | safety_verification_pass_count | safety_verification_pass_rate_pct |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Random | 37 | 41.111111111111114 | 36 | 40.0 | 60.0 | 74 | 16 | 6.541124789989757 | 2.579432936655624 | 18.386562906112438 | 14.465221763380201 | 8.167153557852993 | 11.474841596807574 | 6.541124789989757 | 74 | 1.2915759410662255 | 0.010124484809999687 | 48 | 6.83285158685217 | 3.043212176223585 | 58.202926734073216 | 139.99566382653506 | 0.015103143770354144 | 90 | 0 | 0.0 | 37 | 41.111111111111114 | 37 | 41.111111111111114 |
| Search-only | 27 | 30.0 | 26 | 28.88888888888889 | 71.11111111111111 | 69 | 21 | 7.333318090870619 | 5.612659522545898 | 11.168008670511972 | 17.370926071009155 | 16.436452934427166 | 11.998879779259784 | 7.333318090870619 | 69 | 2.1545285649047505 | 0.02130003098612382 | 41 | 7.171027048885755 | 2.773451749061796 | 71.60825356262345 | 153.4937792339684 | 0.018882536419698327 | 90 | 0 | 0.0 | 27 | 30.0 | 42 | 46.666666666666664 |
| Independent LLM | 80 | 91.95402298850574 | 79 | 90.80459770114942 | 9.195402298850581 | 85 | 2 | 1.4818098333990324 | 1.08352266606514 | 1.2413398095501387 | 5.0222914888744485 | 4.503083248864516 | 2.3759514320069632 | 1.4818098333990324 | 85 | 0.36505800823443824 | 0.0 | 83 | 5.2699822811786206 | 1.3260187811089235 | 17.485987941066394 | 13.568654530293642 | 0.0038308091844513606 | 87 | 0 | 0.0 | 80 | 91.95402298850574 | 5 | 5.747126436781609 |
| Scenic-inspired DSL | 73 | 85.88235294117646 | 72 | 84.70588235294117 | 15.294117647058826 | 78 | 7 | 1.5656980399226599 | 1.0793004065381282 | 2.213683900124812 | 5.95453861733218 | 4.503083248864516 | 4.189233439176722 | 1.5656980399226599 | 78 | 0.23585321299281609 | 0.0 | 75 | 5.508495151967728 | 1.4761799248374983 | 18.8027384453825 | 25.432146190603017 | 0.00520768678693123 | 85 | 0 | 0.0 | 73 | 85.88235294117646 | 6 | 7.0588235294117645 |
| ChatScene-inspired | 61 | 68.53932584269663 | 61 | 68.53932584269663 | 31.460674157303373 | 88 | 1 | 5.8737276894413535 | 1.885393021420024 | 13.223389572398114 | 7.835830221222324 | 4.511150523886008 | 7.048251740392542 | 5.8737276894413535 | 88 | 0.7034893305119676 | 0.0 | 70 | 4.742694758098558 | 1.8578984402033467 | 54.42930455496598 | 125.26567191875495 | 0.013188680176904914 | 89 | 0 | 0.0 | 61 | 68.53932584269663 | 28 | 31.46067415730337 |
| Proposed G2V | 68 | 80.0 | 66 | 77.6470588235294 | 22.352941176470594 | 80 | 5 | 3.627654901142969 | 1.172310068564519 | 15.149803015360934 | 7.230716448856449 | 4.543192272653273 | 6.627788452133554 | 3.627654901142969 | 80 | 0.1283994064690769 | 0.0 | 67 | 6.009413723954351 | 1.951165413792948 | 44.43729982154074 | 186.8067288135932 | 0.007672240520249741 | 85 | 0 | 0.0 | 68 | 80.0 | 12 | 14.117647058823529 |

# Missingness report

| method | valid_completed | finite_ttc | missing_ttc | missing_pct | missing_status_counts |
|---|---|---|---|---|---|
| Random | 90 | 74 | 16 | 17.77777777777778 | non_closing=12; outside_lateral_corridor=4 |
| Search-only | 90 | 69 | 21 | 23.333333333333332 | non_closing=14; outside_lateral_corridor=7 |
| Independent LLM | 87 | 85 | 2 | 2.2988505747126435 | non_closing=2 |
| Scenic-inspired DSL | 85 | 78 | 7 | 8.235294117647058 | non_closing=7 |
| ChatScene-inspired | 89 | 88 | 1 | 1.1235955056179776 | outside_lateral_corridor=1 |
| Proposed G2V | 85 | 80 | 5 | 5.882352941176471 | non_closing=5 |
