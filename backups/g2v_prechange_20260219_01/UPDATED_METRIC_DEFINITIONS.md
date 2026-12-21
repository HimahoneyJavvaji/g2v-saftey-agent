# Updated Metric Definitions

## Collision rate

\[
R_c=100\times\frac{N_{collision}}{N_{valid}}
\]

## Legacy projected TTC

The legacy metric remains the minimum finite result of `projected_time_to_collision()`. It uses longitudinal projection and the frozen 2.5 m lateral conflict corridor.

Missing TTC remains missing. A finite legacy TTC is only a traceability metric.

## Cut-in-aware TTC

The new cut-in TTC is the constant-velocity oriented-rectangle first-overlap time:

\[
TTC_{cut-in}=\min_{t\geq0}\{t:\text{expanded vehicle rectangles overlap}\}
\]

It is reported with one of:

- `finite`
- `no_predicted_conflict`
- `insufficient_evidence`
- `invalid_measurement`

## Minimum centre distance

\[
d_{centre,t}=\sqrt{(x_e-x_n)^2+(y_e-y_n)^2}
\]

\[
d_{centre}=\min_t d_{centre,t}
\]

## Minimum bounding-box clearance

\[
C_{box,t}=SAT\ clearance(ego_box_t,npc_box_t)
\]

\[
C_{box}=\min_t C_{box,t}
\]

Overlapping boxes report 0 m. Invalid geometry remains null with explicit status.

## TTC-critical event

A TTC-critical event is a valid run with finite cut-in TTC below 1.0 s. Insufficient TTC is not classified as TTC-safe.

## Safety violation

\[
collision \lor (finite TTC<1.0s) \lor (centre distance<8.0m)
\]

Components remain available separately.

## Risk class

- `CRITICAL`: collision or finite TTC below 1 s.
- `NEAR_CRITICAL`: finite TTC below 2 s.
- `NON_CRITICAL`: finite TTC at or above 2 s or evidence-backed no predicted conflict.
- `UNKNOWN`: TTC missing or invalid.
- `INVALID`: run is incomplete or not valid.

## Cut-in completion

A cut-in is completed only when the NPC lane ID reaches the intended ego target lane. Beginning or attempting a transition does not count as completion.

## Target-versus-actual speed error

\[
MAE_k=\frac{1}{N}\sum_i|target_i-actual_i|
\]

Ego and NPC errors are reported separately.

## Historical result compatibility

Existing CSV/JSON files are not recalculated or overwritten. New fields are additive. An existing legacy file without cut-in status should be interpreted conservatively as insufficient TTC evidence unless it contains a finite legacy TTC.
