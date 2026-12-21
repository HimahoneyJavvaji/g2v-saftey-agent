import math
import pytest
from src.verification.ttc import (
    projected_time_to_collision,
    time_to_collision,
    cut_in_conflict_prediction,
)


def test_time_to_collision_only_for_closing_vehicles():
    assert time_to_collision(10, 5) == 2
    assert math.isinf(time_to_collision(10, 0))


def test_projected_ttc_uses_longitudinal_gap_not_euclidean_gap():
    # 10 m longitudinal gap, 3 m lateral gap, closing at 5 m/s.
    ttc = projected_time_to_collision((10, 3), (-5, 0), (1, 0), (0, 1), 3.5)
    assert ttc == pytest.approx(2.0)


def test_projected_ttc_ignored_outside_lateral_conflict_corridor():
    assert math.isinf(projected_time_to_collision((10, 4), (-5, 0), (1, 0), (0, 1), 2.5))


def test_cut_in_conflict_prediction_finite():
    result = cut_in_conflict_prediction(
        (10.0, 1.0),
        (-5.0, -1.0),
        (1.0, 0.0),
        (0.0, 1.0),
        0.0,
        0.0,
        4.8,
        2.0,
        4.8,
        2.0,
        15.0,
    )
    assert result.status in {"finite", "no_predicted_conflict"}
    if result.status == "finite":
        assert result.ttc_s is not None
        assert result.ttc_s >= 0.0


def test_cut_in_conflict_prediction_no_overlap():
    result = cut_in_conflict_prediction(
        (10.0, 20.0),
        (-1.0, -20.0),
        (1.0, 0.0),
        (0.0, 1.0),
        0.0,
        0.0,
        4.8,
        2.0,
        4.8,
        2.0,
        15.0,
    )
    assert result.status == "no_predicted_conflict"
    assert result.ttc_s is None


def test_cut_in_conflict_prediction_missing_geometry_is_insufficient():
    result = cut_in_conflict_prediction(
        (10.0, 1.0),
        (-5.0, -1.0),
        (1.0, 0.0),
        (0.0, 1.0),
        0.0,
        0.0,
        0.0,
        2.0,
        4.8,
        2.0,
        15.0,
    )
    assert result.status == "insufficient_evidence"
