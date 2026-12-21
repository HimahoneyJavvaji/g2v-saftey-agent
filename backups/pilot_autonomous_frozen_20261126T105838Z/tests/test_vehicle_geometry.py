import json
import math
from types import SimpleNamespace
from unittest.mock import patch

from src.carla_sim.simulator import (
    _bounding_box_dimensions_m,
    _bounding_box_record,
    _bounding_box_world_vertices,
    _cut_in_prediction_with_bounding_boxes,
    _lane_transition_evidence,
    _relative_velocity_ego_axes,
    _waypoint_identity,
    _waypoint_record,
)
from src.verification.distance import (
    bounding_box_geometry_from_vertices,
    euclidean_distance,
    oriented_bounding_box_clearance,
    oriented_bounding_box_clearance_from_vertices,
)
from src.verification.safety_verifier import verify_samples


def test_centre_distance_is_planar_and_independent_of_box_dimensions():
    assert euclidean_distance((0.0, 0.0), (3.0, 4.0)) == 5.0


def test_oriented_bounding_box_clearance_separated():
    clearance, status = oriented_bounding_box_clearance(
        (0.0, 0.0), 0.0, 4.0, 2.0,
        (8.0, 0.0), 0.0, 4.0, 2.0,
    )
    assert status == "separated"
    assert clearance == 4.0


def test_oriented_bounding_box_clearance_overlapping():
    clearance, status = oriented_bounding_box_clearance(
        (0.0, 0.0), 0.0, 4.0, 2.0,
        (1.0, 0.0), 0.0, 4.0, 2.0,
    )
    assert status == "overlapping"
    assert clearance == 0.0


def test_carla_0915_vehicle_bounding_box_property_uses_world_vertices():
    class MockBoundingBox:
        def __init__(self, vertices):
            self.vertices = vertices
            self.received_transform = None

        def get_world_vertices(self, transform):
            self.received_transform = transform
            return self.vertices

    class MockVehicle:
        def __init__(self, vertices, transform):
            self.bounding_box = MockBoundingBox(vertices)
            self.transform = transform

        def get_transform(self):
            return self.transform

    ego_vertices = [
        type("Point", (), {"x": x, "y": y})()
        for x, y in ((-2, -1), (-2, 1), (2, -1), (2, 1))
    ]
    npc_vertices = [
        type("Point", (), {"x": x, "y": y})()
        for x, y in ((6, -1), (6, 1), (10, -1), (10, 1))
    ]
    ego_transform = object()
    npc_transform = object()
    ego = MockVehicle(ego_vertices, ego_transform)
    npc = MockVehicle(npc_vertices, npc_transform)

    ego_world_vertices = _bounding_box_world_vertices(
        ego.bounding_box,
        ego_transform,
    )
    npc_world_vertices = _bounding_box_world_vertices(
        npc.bounding_box,
        npc_transform,
    )
    clearance, status = oriented_bounding_box_clearance_from_vertices(
        ego_world_vertices,
        npc_world_vertices,
    )

    assert ego.bounding_box.received_transform is ego_transform
    assert npc.bounding_box.received_transform is npc_transform
    assert status == "separated"
    assert clearance == 4.0
    assert not hasattr(ego, "get_bounding_box")
    assert not hasattr(npc, "get_bounding_box")


def test_cut_in_prediction_receives_dimensions_from_bounding_box_extents():
    class MockBoundingBox:
        def __init__(self, x_extent, y_extent):
            self.extent = type(
                "Extent",
                (),
                {"x": x_extent, "y": y_extent},
            )()

    ego_box = MockBoundingBox(2.2, 0.95)
    npc_box = MockBoundingBox(2.4, 1.0)

    assert _bounding_box_dimensions_m(ego_box) == (4.4, 1.9)
    assert _bounding_box_dimensions_m(npc_box) == (4.8, 2.0)

    with patch("src.carla_sim.simulator.cut_in_conflict_prediction") as predict:
        _cut_in_prediction_with_bounding_boxes(
            (10.0, 1.0),
            (-2.0, 0.0),
            (1.0, 0.0),
            (0.0, 1.0),
            0.0,
            0.1,
            ego_box,
            npc_box,
            15.0,
        )

    predict.assert_called_once_with(
        (10.0, 1.0),
        (-2.0, 0.0),
        (1.0, 0.0),
        (0.0, 1.0),
        0.0,
        0.1,
        4.4,
        1.9,
        4.8,
        2.0,
        15.0,
    )


def test_world_vertex_clearance_respects_box_offset_and_orientation():
    # These are transformed CARLA corners, not rectangles centered on
    # actor locations; the first footprint is rotated relative to the second.
    first_vertices = [
        type("Point", (), {"x": x, "y": y})()
        for x, y in ((-1, 1), (1, -1), (1, 1), (-1, -1))
    ]
    second_vertices = [
        type("Point", (), {"x": x, "y": y})()
        for x, y in ((4, 1), (6, -1), (6, 1), (4, -1))
    ]

    clearance, status = oriented_bounding_box_clearance_from_vertices(
        first_vertices,
        second_vertices,
    )

    assert status == "separated"
    assert clearance == 3.0


def test_geometry_reports_projection_gap_euclidean_distance_and_overlap():
    def vertices(points):
        return [
            SimpleNamespace(x=x, y=y)
            for x, y in points
        ]

    square = vertices(((-1, -1), (-1, 1), (1, -1), (1, 1)))
    diagonal_square = vertices(
        ((1.1, 1.1), (1.1, 3.1), (3.1, 1.1), (3.1, 3.1))
    )
    geometry = bounding_box_geometry_from_vertices(square, diagonal_square)
    legacy_gap, legacy_status = oriented_bounding_box_clearance_from_vertices(
        square,
        diagonal_square,
    )

    assert math.isclose(geometry.projection_gap_m, 0.1)
    assert math.isclose(geometry.euclidean_boundary_distance_m, math.sqrt(0.02))
    assert geometry.relation == "separated"
    assert geometry.overlap is False
    assert geometry.projection_gap_m == legacy_gap
    assert geometry.projection_status == legacy_status

    touching = bounding_box_geometry_from_vertices(
        square,
        vertices(((1, -1), (1, 1), (3, -1), (3, 1))),
    )
    assert touching.projection_status == "separated"
    assert touching.relation == "touching"
    assert touching.overlap is False
    assert touching.euclidean_boundary_distance_m == 0.0

    overlapping = bounding_box_geometry_from_vertices(
        square,
        vertices(((0, -0.5), (0, 0.5), (1.5, -0.5), (1.5, 0.5))),
    )
    assert overlapping.relation == "overlapping"
    assert overlapping.overlap is True
    assert overlapping.euclidean_boundary_distance_m == 0.0


def test_invalid_vertices_keep_missing_geometry_explicit():
    geometry = bounding_box_geometry_from_vertices(
        [SimpleNamespace(x=float("nan"), y=0.0)],
        [SimpleNamespace(x=1.0, y=1.0)],
    )

    assert geometry.projection_gap_m is None
    assert geometry.euclidean_boundary_distance_m is None
    assert geometry.relation == "insufficient_evidence"
    assert geometry.overlap is None
    assert json.dumps(geometry.__dict__, allow_nan=False)


def test_bounding_box_record_preserves_dimensions_offset_rotation_and_vertices():
    vertices = [
        SimpleNamespace(x=float(index), y=float(index + 1), z=0.0)
        for index in range(8)
    ]
    bounding_box = SimpleNamespace(
        extent=SimpleNamespace(x=2.1, y=0.9, z=0.8),
        location=SimpleNamespace(x=0.25, y=-0.1, z=0.4),
        rotation=SimpleNamespace(pitch=1.0, yaw=2.0, roll=3.0),
        get_world_vertices=lambda _transform: vertices,
    )
    record, returned_vertices = _bounding_box_record(bounding_box, object())

    assert record["dimensions_m"] == {
        "length_x": 4.2,
        "width_y": 1.8,
        "height_z": 1.6,
    }
    assert record["local_center_offset_m"] == {
        "x": 0.25,
        "y": -0.1,
        "z": 0.4,
    }
    assert record["local_rotation_deg"]["yaw_deg"] == 2.0
    assert record["world_vertices_xy"][0] == {"x": 0.0, "y": 1.0}
    assert record["world_vertices_status"] == "measured"
    assert returned_vertices == vertices
    assert json.dumps(record, allow_nan=False)


def test_waypoint_identity_and_lane_entry_require_road_section_and_lane():
    def waypoint(road_id, section_id, lane_id):
        return SimpleNamespace(
            road_id=road_id,
            section_id=section_id,
            lane_id=lane_id,
            s=12.5,
            lane_width=3.5,
            lane_type="Driving",
            is_junction=False,
            transform=SimpleNamespace(
                location=SimpleNamespace(x=1.0, y=2.0, z=0.0),
                rotation=SimpleNamespace(pitch=0.0, yaw=90.0, roll=0.0),
            ),
        )

    previous = _waypoint_identity(waypoint(10, 0, 1))
    current = _waypoint_identity(waypoint(20, 0, 1))
    ego = _waypoint_identity(waypoint(20, 0, 1))
    target = _waypoint_identity(waypoint(10, 0, 1))
    events = _lane_transition_evidence(previous, current, ego, target, 4.65)

    assert _waypoint_record(waypoint(20, 0, 1))["road_id"] == 20
    assert previous[2] == current[2]
    assert len(events) == 2
    assert events[0]["event_type"] == "lane_identity_changed"
    assert events[0]["matches_target_lane_identity"] is False
    assert events[0]["matches_ego_lane_identity"] is True
    assert events[1]["event_type"] == "entered_ego_lane_identity"
    assert events[1]["timestamp_s"] == 4.65
    assert json.dumps(events, allow_nan=False)


def test_relative_velocity_world_axes_are_logged_and_invalid_axes_are_missing():
    measured = _relative_velocity_ego_axes(
        (3.0, 4.0),
        SimpleNamespace(x=0.0, y=2.0),
        SimpleNamespace(x=-1.0, y=0.0),
    )
    assert measured == {
        "forward_mps": 4.0,
        "right_mps": -3.0,
        "status": "measured",
    }
    invalid = _relative_velocity_ego_axes(
        (3.0, 4.0),
        SimpleNamespace(x=0.0, y=0.0),
        SimpleNamespace(x=-1.0, y=0.0),
    )
    assert invalid["forward_mps"] is None
    assert invalid["status"] == "invalid_ego_axes"
    assert json.dumps(invalid, allow_nan=False)


def test_verify_samples_exposes_unknown_and_speed_errors():
    result = verify_samples(
        [{
            "timestamp_s": 1.0,
            "distance_m": 4.0,
            "cut_in_ttc_s": None,
            "ttc_status": "insufficient_evidence",
            "ttc_reason": "no_conflict_geometry",
            "closing_speed_mps": 1.0,
            "lane_deviation_m": 0.0,
            "ego_speed_target_kmh": 50.0,
            "ego_speed_kmh_actual": 45.0,
            "npc_speed_target_kmh": 40.0,
            "npc_speed_kmh_actual": 20.0,
            "bounding_box_clearance_m": 0.5,
            "bounding_box_clearance_status": "measured",
            "npc_lane_transition_status": "in_progress",
            "npc_lane_transition_start_s": 5.0,
            "npc_target_lane_id": 1,
        }],
        collision=False,
        completed=True,
        thresholds={
            "critical_ttc_threshold_s": 1.0,
            "near_critical_ttc_threshold_s": 2.0,
        },
    )
    assert result.risk_level == "UNKNOWN"
    assert result.ttc_status == "insufficient_evidence"
    assert result.mean_absolute_ego_speed_error_kmh == 5.0
    assert result.mean_absolute_npc_speed_error_kmh == 20.0
    assert result.cut_in_completed is False


def test_strict_json_rejects_nan_and_infinity():
    payload = {"ttc": None, "nan_value": float("nan")}
    try:
        json.dumps(payload, allow_nan=False)
    except ValueError:
        pass
    else:
        raise AssertionError("strict JSON unexpectedly accepted NaN")


def test_lane_transition_status_reached_target():
    result = verify_samples(
        [{
            "timestamp_s": 8.0,
            "distance_m": 4.0,
            "cut_in_ttc_s": None,
            "ttc_status": "no_predicted_conflict",
            "ttc_reason": "no_overlap",
            "closing_speed_mps": 0.0,
            "lane_deviation_m": 0.0,
            "npc_lane_transition_status": "reached_target",
            "npc_lane_transition_start_s": 5.0,
            "npc_lane_transition_reached_s": 8.0,
            "npc_target_lane_id": 1,
        }],
        collision=False,
        completed=True,
        thresholds={
            "critical_ttc_threshold_s": 1.0,
            "near_critical_ttc_threshold_s": 2.0,
        },
    )
    assert result.cut_in_completed is True
    assert result.lane_transition_status == "reached_target"
    assert result.lane_transition_start_s == 5.0
    assert result.lane_transition_reached_s == 8.0


def test_lane_transition_status_incomplete():
    result = verify_samples(
        [{
            "timestamp_s": 15.0,
            "distance_m": 4.0,
            "cut_in_ttc_s": None,
            "ttc_status": "no_predicted_conflict",
            "ttc_reason": "no_overlap",
            "closing_speed_mps": 0.0,
            "lane_deviation_m": 0.0,
            "npc_lane_transition_status": "in_progress",
            "npc_lane_transition_start_s": 5.0,
            "npc_target_lane_id": 1,
        }],
        collision=False,
        completed=True,
        thresholds={
            "critical_ttc_threshold_s": 1.0,
            "near_critical_ttc_threshold_s": 2.0,
        },
    )
    assert result.cut_in_completed is False
    assert result.lane_transition_status == "in_progress"


def test_explicit_incomplete_path_entry_overrides_legacy_reached_status():
    result = verify_samples(
        [{
            "timestamp_s": 4.65,
            "distance_m": 50.7,
            "cut_in_ttc_s": None,
            "ttc_status": "no_predicted_conflict",
            "ttc_reason": "no_overlap",
            "closing_speed_mps": 0.0,
            "lane_deviation_m": 0.0,
            "npc_lane_transition_status": "reached_target",
            "npc_cut_in_completed": False,
            "npc_cut_in_status": "gap_exceeds_initial_distance",
        }],
        collision=False,
        completed=True,
        thresholds={
            "critical_ttc_threshold_s": 1.0,
            "near_critical_ttc_threshold_s": 2.0,
        },
    )

    assert result.cut_in_completed is False
    assert result.lane_transition_status == "incomplete"
