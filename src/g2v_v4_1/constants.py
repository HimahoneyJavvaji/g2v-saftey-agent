"""Frozen V4 safety and scoring constants."""

MINIMUM_CUT_IN_GAP_M = 2.0
CRITICAL_TTC_THRESHOLD_S = 1.0
NEAR_CRITICAL_TTC_THRESHOLD_S = 2.0
MINIMUM_CENTER_DISTANCE_M = 8.0
NEUTRAL_COMPONENT_SCORE = 0.5

SELECTION_WEIGHTS = {
    "critical_scenario_potential": 0.35,
    "batch_diversity": 0.10,
    "region_coverage": 0.10,
    "novelty": 0.20,
    "feedback_alignment": 0.15,
    "generation_reliability": 0.10,
}

SCORING_FORMULA = (
    "S = 0.35*C + 0.10*D + 0.10*R + 0.20*N + 0.15*F + 0.10*G"
)
REGION_COVERAGE_VERSION = "neutral_v1"
