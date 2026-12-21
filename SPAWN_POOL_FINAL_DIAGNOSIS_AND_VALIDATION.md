# Spawn-Pool Final Diagnosis and Validation

## Scope and execution boundary

This report diagnoses and repairs the empty spawn-pair pool from the approved
feasibility pilot. The 90 failed pilot attempts and their consolidated report
remain historical evidence; they were not edited or included as completed
simulations. No actor was spawned, no scenario was run, no experiment output
directory was created, and Ollama was not contacted. CARLA access was limited
to read-only map and waypoint queries.

## 1. Root cause

The pilot's 90 attempts failed before actor spawning because the shared
builder examined the map's 155 official spawn points and accepted no pairs.
This was a validator/construction problem, not evidence that Town10HD_Opt
lacks usable same-direction adjacent driving lanes.

The pilot diagnostics classified each rejection as follows:

| Rejection | Count | Failed condition and evidence |
|---|---:|---|
| Adjacent lane or NPC route unavailable | 142 | The builder always offset to the right. Of the 88 offset failures, 79 encountered a non-driving right neighbor (usually a shoulder) and 9 had no right neighbor. In 66 of the 79 shoulder cases, a same-direction driving lane existed on the left. The other failures rejected a 40 m `Waypoint.next()` result when its road ID changed or when the result was a junction. |
| Route infeasible | 13 | The successor route was classified as a junction route or was rejected when a continuous lane crossed a road/section boundary and no longer had the exact original `(road_id, section_id, lane_id)`. |
| **Total** | **155** | All official spawn points were rejected; no pool was produced. |

The detailed prior pilot inspection found that all available 40 m successors in
the 54 gap-related cases had different road IDs from their starting waypoints.
Twenty-two cases had only junction successors; 32 had at least one non-junction
successor. These are separate observations about the 54 cases, not additional
failures to add to the table.

A read-only Town10HD_Opt waypoint sample illustrates the side-selection bug:
road 0, section 0, lane -2 is a Driving lane with forward vector approximately
`(0.00682, -0.99998)`. Its right neighbor is lane -3 of type Shoulder; its left
neighbor is lane -1 of type Driving and points in the same direction. This
sample illustrates why a fixed right offset can reject a location; it is not
one of the final four pool entries.

The map also demonstrates that a road-ID change is not, on its own, a route
break. For example, from road 3, section 0, the 40 m successor remains a
non-junction Driving waypoint on road 10, section 0, with the corresponding
lane still adjacent. The old same-section requirement discarded such routes.

**Conclusion:** Town10HD_Opt is suitable for the required geometry under
topology-aware lane-side selection and continuity checks. The main cause was
an unnecessarily restrictive algorithmic assumption (right-only adjacency
and exact road/section identity), not an unsuitable map. The original
scenario bounds did not need to be changed.

## 2. Original versus revised conditions

| Concern | Original behavior | Revised behavior |
|---|---|---|
| Candidate locations | Scanned 155 official spawn points | Enumerates map Driving waypoints at 2 m spacing |
| Adjacent lane | Selected a fixed right-side offset | Searches both left and right; requires a Driving, same-direction direct neighbor and preserves that same side throughout the validated route |
| Direction | Accepted any positive heading-vector dot product | Requires headings to agree within 45 degrees |
| Road/section changes | Rejected changes in road or section identity | Follows unique, successive non-junction CARLA waypoints; road/section IDs may change if lane type, direction, continuity, and adjacency remain valid |
| Route horizon | Mixed the initial gap into route-lookahead values, risking gap double-counting | Separates vehicle travel distance from initial gap and validates their sum |
| Scenario-specific geometry | Rechecked route length and transforms, but not whether the NPC remained ahead at cut-in | Revalidates the individual gap, speeds, cut-in time, route, and adjacency at the NPC's predicted cut-in position |
| Cut-in lane target | Compared the NPC with the ego's current road/section/lane identity | Resolves the ego-lane waypoint at the NPC's current longitudinal position and uses the validated adjacent side |
| Fingerprint | Primarily reflected spawn transforms | Includes normalized map name, spacing, route limits, all pair IDs, and both-lane route signatures; fingerprint is JSON-round-trip stable |

For the approved bounds, the maximum NPC travel distance before cut-in is

`60 km/h / 3.6 * 8 s = 133.333 m`.

The maximum aligned route corridor is therefore

`40 m maximum initial gap + 133.333 m maximum travel = 173.333 m`.

The pool's `maximum_route_length_m` denotes the travel component; the
fingerprint and metadata also explicitly store
`validated_corridor_length_m = 173.333 m`. This avoids counting the gap twice.
The `initial_distance_m` parameter continues to denote CARLA lane-route
distance. Projected and Euclidean separation are recorded separately because
curvature and lane offset make them differ slightly.

## 3. Selected map and topology evidence

The active CARLA server reported version **0.9.15** and map
`Carla/Maps/Town10HD_Opt`. The map exposes 155 official spawn points and
3,066 generated waypoints at 2 m spacing. No map was loaded or changed during
this validation.

The revised scan examined 1,600 non-junction Driving waypoints and 3,200
left/right lane-side candidates. It found four deterministic directed
spawn-pair candidates. Every retained candidate passed:

- Driving-lane type checks for ego and NPC.
- Same-direction heading checks and direct lateral adjacency checks.
- Successor continuity at 2 m route steps, with no junction waypoint and no
  unresolved branch before the end of the validated corridor.
- Route-wide adjacency on the same lateral side, including across
  road/section ID changes.
- Finite transforms, positive NPC-ahead geometry, and at least 2 m horizontal
  spawn separation.

The route signatures contain 88 paired waypoint samples per candidate,
including the route start and the end of the 173.333 m corridor. They
demonstrate the actual road-ID transitions rather than assuming an unchanged
road ID:

- The road-3 corridor proceeds through roads **3 → 0 → 10 → 17 → 7**.
- The road-7 corridor proceeds through roads **7 → 17 → 10 → 0 → 3**.

All sections in these representative routes are section 0. Lane IDs change
across road transitions, while each sampled ego/NPC pair remains adjacent and
same-direction. These are continuous CARLA successor paths, not inferred
connections between unrelated road IDs.

### Valid pool entries

The `NPC side` column is the NPC lane's side relative to the ego lane at the
pool origin. Gap and separation columns are measured at the 40 m maximum
initial route distance. They are map/topology measurements, not actor-spawn
or simulation results.

| Pair ID | Ego base `(road, section, lane)` | NPC base `(road, section, lane)` | NPC side | NPC waypoint at 40 m | Projected gap | Euclidean separation | Route samples |
|---|---|---|---|---|---:|---:|---:|
| `spawn-05496421ba6ce0d3` | `(7, 0, -1)` | `(7, 0, -2)` | Right | `(10, 0, 2)` | 40.06 m | 40.21 m | 88 |
| `spawn-152fc425a2df1712` | `(3, 0, -1)` | `(3, 0, -2)` | Right | `(10, 0, -2)` | 41.67 m | 41.78 m | 88 |
| `spawn-192f7b6aa8b51d94` | `(3, 0, -2)` | `(3, 0, -1)` | Left | `(10, 0, -1)` | 39.86 m | 40.98 m | 88 |
| `spawn-6687f968caae30eb` | `(7, 0, -2)` | `(7, 0, -1)` | Left | `(10, 0, 1)` | 40.02 m | 40.18 m | 88 |

These are four directed assignments across two physical road corridors. The
NPC is placed ahead along its adjacent-lane route; positive projected gap and
finite separation were checked for each maximum-gap transform.

### Rejection diagnostics

Across the 3,200 candidate lane sides, the builder recorded:

| Category | Count |
|---|---:|
| Adjacent waypoint is not Driving | 954 |
| Adjacent Driving waypoint is opposing direction | 742 |
| Route is junction-constrained, discontinuous, branching, or ceases to be adjacent | 1,500 |
| **Valid directed pairs** | **4** |

The pool metadata preserves category counts and up to five detailed waypoint
samples per rejection category. Each sample records side, reason, road ID,
section ID, lane ID, lane type, junction status, heading, and world transform.
Scenario-specific failures carry the pair ID, parameter values, validation
stage, predicted gap, and reason.

## 4. Scenario-parameter revalidation

`resolve_spawn_pair` now revalidates the generated scenario before actor
spawning. It verifies finite positive speeds and cut-in time, validates the
individual gap and route against the pool, and checks that the NPC remains
more than 2 m ahead under the nominal constant-speed estimate:

`gap_at_cut_in = initial_distance + (npc_speed - ego_speed) * cut_in_time`.

It also verifies that the ego and NPC lanes remain adjacent at the NPC's
predicted cut-in position. Rejections are persisted as
`scenario_spawn_pair_infeasible`; they are not silently discarded and do not
count as completed simulations.

A read-only boundary check evaluated the 16 extreme combinations of
`initial_distance_m`, ego speed, NPC speed, and cut-in time against all four
pairs: **48 of 64 pair/combination checks passed geometry validation**. The
other 16 checks are four combinations repeated across four pairs. Those
combinations have an estimated gap at or below 2 m:

| Initial gap | Ego speed | NPC speed | Cut-in time | Estimated gap at cut-in |
|---:|---:|---:|---:|---:|
| 5 m | 20 km/h | 15 km/h | 8 s | -6.111 m |
| 5 m | 60 km/h | 15 km/h | 2 s | -20 m |
| 5 m | 60 km/h | 15 km/h | 8 s | -95 m |
| 40 m | 60 km/h | 15 km/h | 8 s | -60 m |

This is a constant-speed geometry precheck, not a claim about actual CARLA
vehicle dynamics. The parameter bounds are unchanged; these invalid
combinations will be recorded as failed attempts if generated.

## 5. Determinism, fingerprint, persistence, and fairness

The final read-only CARLA check built the pool twice with the same map,
parameters, and waypoint spacing:

- Pool ID in both builds: **`ebfd6786fd22c391`**.
- Pair count in both builds: **4**.
- Fingerprints equal: **yes**.
- JSON serialization/deserialization preserves the fingerprint: **yes**.
- Recomputed fingerprint SHA-256 prefix matches the pool ID: **yes**.

The pool is sorted deterministically, and pair IDs hash their topology and
route signatures. `select_spawn_pair` selects by the attempt's deterministic
`run_seed`. The runner initializes the same seeded RNG sequence independently
for each method, so the same master seed and attempt index yield the same
`run_seed` and pair selection across all six methods. A focused test covers
method-independent selection.

After adding an explicit requirement that the selected left/right relationship
remain constant across the full route, a read-only rebuild against CARLA 0.9.15
again returned pool ID **`ebfd6786fd22c391`** and the same four pair IDs. This
check queried map topology only; it did not spawn actors.

The existing persistence path calls the runner's pool callback immediately
after construction and before actor spawning. The callback validates and
atomically persists the pool ID and fingerprint; resume rejects a mismatch
before actor spawning. Existing enforcement tests cover that ordering and
changed-pool rejection.

## 6. Cut-in controller and lane-entry evidence

The controller now resolves the target lane at the NPC's current longitudinal
position by advancing the ego lane route by the measured positive center gap.
It then follows only the adjacent side validated by the selected pair. Route
successors may change road/section IDs when continuity and same-direction
checks still hold.

Lane-entry verification compares the NPC with that target-lane waypoint at the
NPC station, not with the ego waypoint behind it. The output adds
`npc_entered_target_lane_identity_this_tick`; the existing
`npc_entered_ego_lane_identity_this_tick` retains its literal meaning and only
reports a full identity match with the ego's current waypoint. This corrects
false negatives caused by road/section ID transitions without conflating the
two observations.

This controller change is unit-tested, but has **not** been validated with
actors or an executed cut-in; that requires an approved future pilot.

## 7. Tests and validation results

- Full automated suite in the project virtual environment: **163 passed**.
- Python compilation for the CARLA-targeted Python 3.7 runtime: **70 project
  files compiled** (`src`, `scripts`, and `tests`).
- Read-only CARLA server check: **0.9.15**, active map
  `Carla/Maps/Town10HD_Opt`.
- Read-only spawn-pool construction: **4 valid pairs**, stable ID and
  fingerprint, with no actor spawning.
- Read-only scenario boundary check: **48 valid pair/parameter checks and 16
  explicit geometry rejections**, as described above.

New and extended tests cover road/section transitions, junction and route
rejections, left/right adjacent-lane selection, rejection when the adjacent
side changes along a route, heading validity, scenario gap revalidation,
route-signature fingerprints, JSON-round-trip persistence, same-seed pair
selection across methods, cut-in control across road changes, and target-lane
entry evidence. The full suite also passed the existing attempt persistence,
resume, and changed-pool-before-spawn tests.

## 8. Historical preservation and changed files

A pre-edit checkpoint was created in the session state. A SHA-256 manifest
then covered all **2,401 files** under `results`. After implementation,
**2,401/2,401 files matched**, with zero changed, missing, or added result
files. The historical `results/raw` and `results/processed` subset, excluding
the three already-preserved `g2v_improved_pilot_9101` through
`g2v_improved_pilot_9103` directories, remains **1,294 files**. The prior
consolidated pilot report's recorded historical digest
`97dd21c9bca069eb749527dace5404ecedd4385541d1959b445275affcd13853` remains
unchanged. The prior pilot configuration and consolidated report also match
their pre-edit hashes.

Files changed for this task:

- [vehicles.py](src/carla_sim/vehicles.py) — topology-based pool construction,
  route/fingerprint metadata, constant-side route validation,
  parameter-specific feasibility, deterministic pair selection.
- [cut_in.py](src/carla_sim/cut_in.py) — adjacent-side cut-in control and
  road/section-transition-aware target resolution.
- [simulator.py](src/carla_sim/simulator.py) — corrected route horizon,
  live target-lane resolution, and target-lane evidence.
- [test_vehicle_placement.py](tests/test_vehicle_placement.py) — realistic
  topology, constant-side route, pool, fingerprint, and parameter-feasibility
  tests.
- [test_cut_in_speed.py](tests/test_cut_in_speed.py) — cut-in control and
  target-lane tests.
- [test_simulator_instrumentation.py](tests/test_simulator_instrumentation.py)
  — separate target-lane/ego-identity evidence test.
- [pilot_g2v_spawn_pool_v2.yaml](config/pilot_g2v_spawn_pool_v2.yaml) — new,
  proposed pilot configuration; the approved historical pilot YAML is
  unchanged.
- `SPAWN_POOL_FINAL_DIAGNOSIS_AND_VALIDATION.md` — this report.

No historical result, attempt, report, or configuration was edited. The
original 90 failed attempts remain preserved and are not counted as
completions.

## 9. Proposed fresh pilot configuration and seed plan

The separate proposed configuration is
[pilot_g2v_spawn_pool_v2.yaml](config/pilot_g2v_spawn_pool_v2.yaml). It keeps
the six active methods, the existing parameter bounds, safety thresholds,
method definitions, attempt ceiling, target completion count, and candidate
selection weights. It adds only the 2 m waypoint-pool spacing and a new
non-overlapping pilot seed range.

| Proposed seed | Proposed experiment ID | Maximum attempts per method | Target valid completions per method |
|---:|---|---:|---:|
| 9111 | `g2v_spawn_pool_v2_9111` | 5 | 3 |
| 9112 | `g2v_spawn_pool_v2_9112` | 5 | 3 |
| 9113 | `g2v_spawn_pool_v2_9113` | 5 | 3 |

These seeds and IDs were not present in the existing raw/processed experiment
directories. This is a proposal only. **No pilot, confirmatory experiment, or
full experiment has been launched; approval is required before execution.**

## 10. Remaining limitations

1. Four directed pairs represent only two physical road corridors. This is a
   small pool, so it may limit spawn-location diversity and cause repeated
   selection. It is not evidence of scenario diversity or superiority.
2. Read-only topology validation cannot establish that CARLA can spawn the
   requested actor blueprints at these transforms, that no map prop blocks
   them, or that the cut-in controller completes successfully. Those require
   CARLA actor execution in an approved pilot.
3. The scenario feasibility estimate assumes constant target speeds. CARLA
   acceleration and controller behavior may change the realized gap; result
   logs must retain actual speeds and all execution failures.
4. Route-distance initial gaps and projected/Euclidean gaps differ slightly
   on curved lanes. Future analysis must preserve the separate recorded
   measurements and must not silently reinterpret one as another.
5. Candidate-pool geometry is shared across methods, but the approved failed
   pilot's empty-pool attempts cannot be retroactively converted into valid
   completions.
