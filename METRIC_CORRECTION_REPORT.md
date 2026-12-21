# Metric Correction Report

## TTC corrections

The existing projected longitudinal TTC is preserved in [src/verification/ttc.py](/C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/src/verification/ttc.py), `projected_time_to_collision()`, as the traceability metric.

A second cut-in-aware metric is implemented by `cut_in_conflict_prediction()`.

Assumptions:

- Constant relative velocity over the remaining 15-second horizon.
- Constant headings over the prediction horizon.
- Vehicle rectangles represented by oriented projected half-length and half-width.
- The relative vehicle positions and velocities are expressed in the ego forward/right frame.
- The two rectangles are expanded by a Minkowski-style slab calculation.
- The result is a conflict prediction, not a collision prediction for deformable bodies.

The output status is:

- `finite`: a rectangle-overlap time was predicted.
- `no_predicted_conflict`: relative motion does not enter both vehicle extents within the horizon.
- `insufficient_evidence`: dimensions or motion are missing or invalid.
- `invalid_measurement`: heading or vector evidence is invalid.

The exact algorithm is a slab intersection for oriented rectangle projections. It does not arbitrarily widen the legacy 2.5 m corridor.

## Missing TTC classification

[src/verification/safety_verifier.py](/C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/src/verification/safety_verifier.py), `classify_risk()` now returns:

- `INVALID` for invalid or incomplete runs.
- `CRITICAL` for collision or finite TTC below 1 s.
- `NEAR_CRITICAL` for finite TTC below 2 s.
- `NON_CRITICAL` for finite evidence at or above 2 s or an evidence-backed no-conflict result.
- `UNKNOWN` for missing TTC status and insufficient/invalid evidence.

Collision, finite TTC, no-predicted-conflict, and missing evidence are distinguishable.

## Centre distance and bounding-box clearance

The existing centre-to-centre planar Euclidean distance is preserved in [src/verification/distance.py](/C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/src/verification/distance.py), `euclidean_distance()`.

The new oriented 2D clearance uses CARLA vehicle bounding-box dimensions and heading:

\[
clearance=\max(0,d)
\]

where \(d\) is the separating distance in a separating-axis test. Overlapping rectangles return zero and `overlapping`.

It does not use height or three-dimensional volume.

## Trajectory and cut-in logging

[src/carla_sim/simulator.py](/C:/Users/User/Downloads/av_safety_agent_expanded_comparison/av_safety_agent/src/carla_sim/simulator.py) now records per-tick:

- Ego/NPC positions
- Ego/NPC headings
- Ego/NPC lane IDs
- Relative longitudinal/lateral gaps
- Actual and target speeds
- Legacy TTC and cut-in TTC status
- Bounding-box clearance
- NPC target lane
- NPC transition status and timestamps

Cut-in completion is measured by reaching the intended target lane. A controller attempt alone is not considered success.

## Speed tracking

Target and actual speed are saved for every tick. `SafetyResult` now includes mean absolute ego and NPC target-versus-actual speed errors.

No definitive root cause for large NPC speed error can be established by unit tests alone. The implementation records the raw evidence needed to determine whether the controller, lane waypoint transition, braking, or physics is responsible.

## Strict JSON

Result, attempt-event, runtime, memory, and metadata JSON writes use `allow_nan=False` where applicable. Non-finite TTC is no longer emitted as `Infinity`; it is represented by `null` plus an explicit TTC status and reason.

## Trust assessment

Trustworthy after a real run:

- Per-tick trajectory coordinates and lane IDs
- Centre distance
- Bounding-box clearance
- Target and actual speed
- Explicit TTC status
- Collision and completed-state records

Not sufficient for a strong safety claim:

- Missing TTC should be treated as UNKNOWN or no-predicted-conflict, never as proven safety.
- Raw pilot JSON from before this correction remains legacy evidence and must not be silently recalculated.
