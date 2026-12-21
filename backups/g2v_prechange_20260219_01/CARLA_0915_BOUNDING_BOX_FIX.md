# CARLA 0.9.15 Bounding-Box API Correction

`carla.Vehicle` does not provide `get_bounding_box()`. The simulator now reads each vehicle's supported `bounding_box` property and calls `BoundingBox.get_world_vertices(vehicle.get_transform())` for both ego and NPC vehicles.

Clearance is computed from the resulting world-space corners. This includes the bounding box's actual extents, local center offset, and orientation after the actor transform, rather than approximating the box from the actor center and dimensions. The existing planar center-to-center distance and all TTC logic are unchanged. The clearance remains a 2D projected separating-axis estimate.

Mock-based tests cover the CARLA property/method access for both vehicles and clearance from world-space corners; no live CARLA server is required.
