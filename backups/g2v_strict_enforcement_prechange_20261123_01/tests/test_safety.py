from src.verification.safety_verifier import classify_risk, verify_samples


def test_collision_always_critical() -> None:
    assert classify_risk(True, 10.0, True, 1.0, 2.0) == "CRITICAL"


def test_incomplete_run_invalid() -> None:
    assert classify_risk(False, None, False, 1.0, 2.0) == "INVALID"


def test_missing_ttc_is_unknown_not_noncritical() -> None:
    assert classify_risk(False, None, True, 1.0, 2.0, "insufficient_evidence") == "UNKNOWN"
    assert classify_risk(False, None, True, 1.0, 2.0, "invalid_measurement") == "UNKNOWN"


def test_no_predicted_conflict_is_noncritical() -> None:
    assert classify_risk(False, None, True, 1.0, 2.0, "no_predicted_conflict") == "NON_CRITICAL"


def test_verification_retains_maximum_measured_closing_speed() -> None:
    result = verify_samples(
        [
            {"timestamp_s": 0.0, "distance_m": 20.0, "ttc_s": 4.0, "closing_speed_mps": 5.0},
            {"timestamp_s": 0.1, "distance_m": 19.0, "ttc_s": 3.8, "closing_speed_mps": 6.5},
        ],
        collision=False,
        completed=True,
        thresholds={"critical_ttc_threshold_s": 1.0, "near_critical_ttc_threshold_s": 2.0},
    )

    assert result.max_closing_speed_mps == 6.5


def _ttc_sample(ttc_s, **updates):
    row = {
        "timestamp_s": 1.0,
        "distance_m": 10.0,
        "ttc_s": ttc_s,
        "lane_deviation_m": 0.0,
    }
    row.update(updates)
    return row


def _verify_ttc_samples(samples):
    return verify_samples(
        samples,
        collision=False,
        completed=True,
        thresholds={
            "critical_ttc_threshold_s": 1.0,
            "near_critical_ttc_threshold_s": 2.0,
        },
    )


def test_finite_ttc_filter_skips_none_and_selects_minimum_raw_ttc():
    result = _verify_ttc_samples([
        _ttc_sample(
            None,
            cut_in_ttc_s=1.0,
            ttc_status="finite",
            ttc_reason="finite_cut_in_prediction",
        ),
        _ttc_sample(4.0, ttc_status="finite"),
        _ttc_sample(2.0, ttc_status="finite"),
    ])

    assert result.min_ttc_s == 2.0
    assert result.ttc_status == "finite"
    assert result.ttc_reason == "finite_projected_longitudinal_ttc"


def test_all_missing_raw_ttc_stays_unknown_even_if_cut_in_ttc_is_finite():
    result = _verify_ttc_samples([
        _ttc_sample(
            None,
            cut_in_ttc_s=0.5,
            ttc_status="finite",
            ttc_reason="cut_in_value_without_raw_ttc",
        ),
        _ttc_sample(
            None,
            cut_in_ttc_s=None,
            ttc_status="insufficient_evidence",
            ttc_reason="raw_ttc_unavailable",
        ),
    ])

    assert result.min_ttc_s is None
    assert result.ttc_status == "insufficient_evidence"
    assert result.ttc_reason == "raw_ttc_unavailable"
    assert result.risk_level == "UNKNOWN"
    assert result.min_cut_in_ttc_s == 0.5
    assert result.cut_in_ttc_status == "finite"


def test_non_finite_ttc_values_are_excluded():
    result = _verify_ttc_samples([
        _ttc_sample(float("nan"), ttc_status="invalid_measurement"),
        _ttc_sample(float("inf"), ttc_status="invalid_measurement"),
        _ttc_sample(float("-inf"), ttc_status="invalid_measurement"),
    ])

    assert result.min_ttc_s is None
    assert result.ttc_status == "invalid_measurement"
    assert result.risk_level == "UNKNOWN"


def test_invalid_ttc_values_are_excluded():
    result = _verify_ttc_samples([
        _ttc_sample(-1.0, ttc_status="invalid_measurement"),
        _ttc_sample("not-a-number", ttc_status="invalid_measurement"),
        _ttc_sample(True, ttc_status="invalid_measurement"),
    ])

    assert result.min_ttc_s is None
    assert result.ttc_status == "invalid_measurement"
    assert result.risk_level == "UNKNOWN"


def test_verification_reports_legacy_and_cut_in_ttc_separately():
    result = verify_samples(
        [{
            "timestamp_s": 1.0,
            "distance_m": 8.0,
            "ttc_s": 2.2,
            "ttc_metric": "projected_longitudinal_ttc_s",
            "cut_in_ttc_s": 0.8,
            "ttc_status": "finite",
            "ttc_reason": "constant_velocity_oriented_vehicle_overlap",
            "cut_in_ttc_status": "finite",
            "cut_in_ttc_reason": "constant_velocity_oriented_vehicle_overlap",
            "predicted_future_overlap": True,
            "bounding_box_clearance_m": 0.3,
            "bounding_box_overlap": False,
        }],
        collision=False,
        completed=True,
        thresholds={
            "critical_ttc_threshold_s": 1.0,
            "near_critical_ttc_threshold_s": 2.0,
        },
    )

    assert result.min_ttc_s == 2.2
    assert result.min_ttc_timestamp_s == 1.0
    assert result.min_ttc_metric == "projected_longitudinal_ttc_s"
    assert result.min_cut_in_ttc_s == 0.8
    assert result.min_cut_in_ttc_timestamp_s == 1.0
    assert result.bounding_box_overlap_observed is False
    assert result.predicted_future_overlap_observed is True
    assert result.collision is False


def test_current_box_overlap_does_not_become_a_future_prediction_or_collision():
    result = verify_samples(
        [{
            "timestamp_s": 2.0,
            "distance_m": 4.0,
            "ttc_s": None,
            "cut_in_ttc_s": 0.0,
            "ttc_status": "finite",
            "cut_in_ttc_status": "finite",
            "predicted_future_overlap": False,
            "predicted_overlap_at_t0": True,
            "bounding_box_clearance_m": 0.0,
            "bounding_box_overlap": True,
            "current_bounding_box_overlap": True,
        }],
        collision=False,
        completed=True,
        thresholds={
            "critical_ttc_threshold_s": 1.0,
            "near_critical_ttc_threshold_s": 2.0,
        },
    )

    assert result.bounding_box_overlap_observed is True
    assert result.predicted_future_overlap_observed is False
    assert result.predicted_overlap_at_t0_observed is True
    assert result.collision is False


def test_collision_timestamp_is_not_copied_from_minimum_ttc_time():
    sample = _ttc_sample(1.0, ttc_status="finite", timestamp_s=1.0)
    result = verify_samples(
        [sample],
        collision=True,
        completed=True,
        thresholds={
            "critical_ttc_threshold_s": 1.0,
            "near_critical_ttc_threshold_s": 2.0,
        },
        collision_timestamp_s=4.5,
        collision_timestamp_raw_s=1004.5,
        simulation_start_timestamp_s=1000.0,
        collision_events=[{
            "timestamp_raw_s": 1004.5,
            "timestamp_run_relative_s": 4.5,
            "other_actor_id": 17,
            "other_actor_type_id": "vehicle.test",
        }],
    )

    assert result.collision is True
    assert result.collision_timestamp_s == 4.5
    assert result.min_ttc_timestamp_s == 1.0
    assert result.collision_timestamp_raw_s == 1004.5
    assert result.simulation_start_timestamp_s == 1000.0
    assert result.collision_events[0]["other_actor_id"] == 17


def test_collision_safety_metrics_exclude_collision_and_post_collision_samples():
    samples = [
        {
            "timestamp_s": 0.9,
            "distance_m": 8.0,
            "ttc_s": 2.0,
            "cut_in_ttc_s": 1.5,
            "bounding_box_clearance_m": 0.4,
            "lane_deviation_m": 0.3,
            "closing_speed_mps": 2.0,
            "ttc_status": "finite",
            "cut_in_ttc_status": "finite",
            "bounding_box_overlap": False,
            "predicted_future_overlap": True,
            "predicted_overlap_at_t0": False,
        },
        {
            "timestamp_s": 1.0,
            "distance_m": 4.0,
            "ttc_s": 0.0,
            "cut_in_ttc_s": 0.0,
            "bounding_box_clearance_m": 0.0,
            "lane_deviation_m": 1.0,
            "closing_speed_mps": 8.0,
            "ttc_status": "finite",
            "cut_in_ttc_status": "finite",
            "bounding_box_overlap": True,
            "predicted_future_overlap": False,
            "predicted_overlap_at_t0": True,
        },
        {
            "timestamp_s": 1.1,
            "distance_m": 3.0,
            "ttc_s": 0.0,
            "cut_in_ttc_s": 0.0,
            "bounding_box_clearance_m": 0.0,
            "lane_deviation_m": 2.0,
            "closing_speed_mps": 9.0,
            "ttc_status": "finite",
            "cut_in_ttc_status": "finite",
            "bounding_box_overlap": True,
            "predicted_future_overlap": False,
            "predicted_overlap_at_t0": True,
        },
    ]

    result = verify_samples(
        samples,
        collision=True,
        completed=True,
        thresholds={
            "critical_ttc_threshold_s": 1.0,
            "near_critical_ttc_threshold_s": 2.0,
        },
        collision_timestamp_s=1.0,
        collision_events=[
            {"timestamp_run_relative_s": 1.0},
            {"timestamp_run_relative_s": 1.05},
        ],
    )

    assert result.collision is True
    assert result.collision_timestamp_s == 1.0
    assert result.collision_callback_count == 2
    assert result.min_ttc_s == 2.0
    assert result.min_cut_in_ttc_s == 1.5
    assert result.min_distance_m == 8.0
    assert result.min_bounding_box_clearance_m == 0.4
    assert result.max_lane_deviation_m == 0.3
    assert result.max_closing_speed_mps == 2.0
    assert result.bounding_box_overlap_observed is False


def test_collision_without_timestamp_does_not_use_unclassifiable_samples():
    result = verify_samples(
        [_ttc_sample(0.0, timestamp_s=0.0, distance_m=0.1)],
        collision=True,
        completed=True,
        thresholds={
            "critical_ttc_threshold_s": 1.0,
            "near_critical_ttc_threshold_s": 2.0,
        },
    )

    assert result.collision is True
    assert result.min_ttc_s is None
    assert result.min_cut_in_ttc_s is None
    assert result.min_distance_m is None
    assert result.min_bounding_box_clearance_m is None
    assert result.ttc_status == "insufficient_evidence"
    assert result.ttc_reason == "no_pre_collision_samples_or_collision_timestamp"


def test_non_collision_metrics_use_the_complete_sample_sequence():
    result = verify_samples(
        [
            _ttc_sample(
                3.0,
                timestamp_s=0.0,
                distance_m=8.0,
                cut_in_ttc_s=2.0,
                bounding_box_clearance_m=0.5,
            ),
            _ttc_sample(
                1.0,
                timestamp_s=1.0,
                distance_m=4.0,
                cut_in_ttc_s=0.5,
                bounding_box_clearance_m=0.1,
            ),
        ],
        collision=False,
        completed=True,
        thresholds={
            "critical_ttc_threshold_s": 1.0,
            "near_critical_ttc_threshold_s": 2.0,
        },
    )

    assert result.min_ttc_s == 1.0
    assert result.min_cut_in_ttc_s == 0.5
    assert result.min_distance_m == 4.0
    assert result.min_bounding_box_clearance_m == 0.1


def test_missing_collision_event_and_missing_ttc_keep_timing_unavailable():
    result = verify_samples(
        [_ttc_sample(None, cut_in_ttc_s=None)],
        collision=False,
        completed=True,
        thresholds={
            "critical_ttc_threshold_s": 1.0,
            "near_critical_ttc_threshold_s": 2.0,
        },
    )

    assert result.collision is False
    assert result.collision_timestamp_s is None
    assert result.collision_events is None
    assert result.collision_callback_count is None
    assert result.min_ttc_s is None
    assert result.min_ttc_metric is None
    assert result.min_cut_in_ttc_s is None
    assert result.maneuver_status == "not_started"


def test_failed_maneuver_is_reported_without_claiming_completion():
    result = verify_samples(
        [{
            "timestamp_s": 4.1,
            "distance_m": 9.0,
            "ttc_s": None,
            "cut_in_ttc_s": None,
            "ttc_status": "insufficient_evidence",
            "npc_maneuver_status": "failed",
            "npc_maneuver_failure_reason": "target_lane_unreachable",
            "npc_lane_transition_status": "failed",
            "npc_cut_in_completed": False,
        }],
        collision=False,
        completed=True,
        thresholds={
            "critical_ttc_threshold_s": 1.0,
            "near_critical_ttc_threshold_s": 2.0,
        },
    )

    assert result.maneuver_status == "failed"
    assert result.maneuver_failure_reason == "target_lane_unreachable"
    assert result.lane_transition_status == "failed"
    assert result.cut_in_completed is False