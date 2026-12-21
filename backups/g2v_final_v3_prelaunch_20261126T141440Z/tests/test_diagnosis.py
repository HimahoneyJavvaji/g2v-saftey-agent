from typing import Optional

from src.config_loader import load_config
from src.feedback.diagnosis import diagnose
from src.verification.safety_verifier import SafetyResult


CONFIG = load_config()


def result(*, collision: bool = False, ttc: Optional[float] = 3.0, valid: bool = True, completed: bool = True, issue: str = "none") -> SafetyResult:
    return SafetyResult(valid, completed, collision, ttc, 10.0, 0.0, 2.0, 2.0, "unused", issue)


def test_collision_is_critical() -> None:
    diagnosis = diagnose(result(collision=True, ttc=10.0, issue="collision"), CONFIG)
    assert diagnosis.safety_class == "CRITICAL"
    assert diagnosis.primary_issue == "collision"


def test_ttc_thresholds() -> None:
    assert diagnose(result(ttc=0.5), CONFIG).safety_class == "CRITICAL"
    assert diagnose(result(ttc=1.5), CONFIG).safety_class == "NEAR_CRITICAL"
    assert diagnose(result(ttc=3.0), CONFIG).safety_class == "NON_CRITICAL"


def test_invalid_is_invalid() -> None:
    diagnosis = diagnose(result(ttc=None, valid=False, completed=False, issue="missing_simulation_data"), CONFIG)
    assert diagnosis.safety_class == "INVALID"
    assert diagnosis.recommended_mutation_dimension == "simulation_duration_s"


def test_minimum_distance_selects_interaction_dimension() -> None:
    close = diagnose(SafetyResult(True, True, False, 0.5, 4.0, 0.0, 2.0, 2.0, "unused", "low_ttc"), CONFIG)
    far = diagnose(SafetyResult(True, True, False, 0.5, 20.0, 0.0, 2.0, 2.0, "unused", "low_ttc"), CONFIG)
    assert close.recommended_mutation_dimension == "initial_distance_m"
    assert far.recommended_mutation_dimension == "npc_speed_kmh"


def test_duplicate_selects_different_dimension() -> None:
    diagnosis = diagnose(result(ttc=3.0), CONFIG, duplicate=True)
    assert diagnosis.primary_issue == "redundant_scenario"
    assert diagnosis.recommended_mutation_dimension == "npc_speed_kmh"


def test_feedback_explains_measured_ttc_gap_closing_speed_and_reaction_distance() -> None:
    measured = SafetyResult(
        True, True, False, 0.5, 20.0, 0.0, 2.0, 2.0, "CRITICAL", "low_ttc",
        max_closing_speed_mps=8.0,
        estimated_reaction_distance_m=3.0,
    )
    diagnosis = diagnose(
        measured,
        CONFIG,
        scenario={"ego_speed_kmh": 45.0, "npc_speed_kmh": 35.0},
    )

    assert diagnosis.recommended_mutation_dimension == "npc_speed_kmh"
    assert diagnosis.mutation_direction == "increase"
    assert "minimum projected TTC=0.5 s" in diagnosis.reasoning
    assert "minimum distance=20.0 m" in diagnosis.reasoning
    assert "maximum closing speed=8.0 m/s" in diagnosis.reasoning
    assert "estimated reaction distance=3.0 m" in diagnosis.reasoning


def test_missing_projected_ttc_is_unknown_even_with_separate_cut_in_ttc() -> None:
    measured = SafetyResult(
        valid=True,
        simulation_completed=True,
        collision=False,
        min_ttc_s=None,
        min_distance_m=20.0,
        max_lane_deviation_m=0.0,
        collision_timestamp_s=None,
        min_ttc_timestamp_s=None,
        risk_level="UNKNOWN",
        primary_issue="none",
        ttc_status="insufficient_evidence",
        min_cut_in_ttc_s=0.5,
        cut_in_ttc_status="finite",
    )

    diagnosis = diagnose(measured, CONFIG)

    assert diagnosis.safety_class == "UNKNOWN"
    assert diagnosis.ttc_signal
    assert "not interpreted as safe" in diagnosis.reasoning
    assert "separate cut-in TTC remains supporting evidence only" in diagnosis.reasoning
