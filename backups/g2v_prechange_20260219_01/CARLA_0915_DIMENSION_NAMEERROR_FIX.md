# CARLA Bounding-Box Dimension NameError Correction

The cut-in TTC call referenced `ego_length_m`, `ego_width_m`, `npc_length_m`, and `npc_width_m` without defining them after clearance was changed to use CARLA world-space box vertices.

The simulator now reads each actor's `bounding_box` once. It derives the TTC model's local-axis length and width as twice the absolute CARLA `extent.x` and `extent.y`, respectively. The clearance calculation continues to consume the box's world-space vertices directly; dimensions are not applied a second time. A regression test verifies the exact extent-derived values passed to the TTC predictor.
