# Metric definitions

- Critical scenario: valid completed run with collision or finite projected TTC below 1.0 s.
- Collision rate: collision-affected valid completed runs / valid completed runs.
- TTC: center-projected longitudinal TTC inside the 2.5 m lateral corridor.
- Minimum distance: minimum observed center-to-center Euclidean distance, as preserved/recomputed from sample traces.
- Cut-in TTC: first-overlap time from the oriented-rectangle constant-velocity cut-in predictor.
- Closing speed: maximum per-run longitudinal closing speed (m/s).
- Feasibility: initial_distance_m + ((npc_speed_kmh - ego_speed_kmh) / 3.6) * cut_in_time_s > 2.0 m.
- Diversity: mean pairwise normalized L1 distance over four variable numeric parameters.
- Redundancy: duplicate_flag rate in completed/result records; duplicate threshold is normalized L1 <= 0.005 against the prior method memory.
- Seed-level results: equal-weighted aggregation within each master seed.
