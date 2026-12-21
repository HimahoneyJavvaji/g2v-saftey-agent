# Final Metric Audit

This is an offline audit of the frozen V3 holdout records; no experiment or simulation was rerun.

## Metric inventory

| Metric | Implemented in code? | Present in final data? | Recalculated? | Missing information |
|---|---|---|---|---|
| Collision rate | Yes | Yes | Yes | Repeated collision callbacks not double-counted; run-level collisions are used |
| Projected TTC | Yes | Yes | Yes | Missing values remain missing, with status/reason preserved |
| Minimum inter-vehicle distance | Yes | Yes | Yes | Center/measurement implementation from preserved data |
| Critical-scenario discovery | Yes | Yes | Yes | Valid completed denominator |
| Cut-in TTC | Yes | Yes | Yes | Finite rectangular-overlap TTC count reported |
| Closing speed | Yes | Yes | Yes | Maximum per-run closing speed used |
| Reaction distance | Yes | Yes | Yes | Estimated from ego speed and finite minimum TTC |
| Bounding-box clearance | Yes | Yes | Yes | Preserved measured clearance |
| Safety-verification outcome | Yes | Yes | Yes | Risk/pass interpretation documented below |
| Feasibility violation | Yes | Yes | Yes | Recalculated from frozen formula |