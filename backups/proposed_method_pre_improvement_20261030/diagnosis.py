"""Deterministic diagnosis of measured safety outcomes."""
from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Dict

from src.verification.safety_verifier import SafetyResult


@dataclass(frozen=True)
class SafetyDiagnosis:
    safety_class: str
    primary_issue: str
    recommended_mutation_dimension: str
    mutation_direction: str
    reasoning: str

    def as_dict(self) -> Dict[str, str]:
        return asdict(self)

    def __getitem__(self, key: str) -> str:
        return self.as_dict()[key]


def diagnose(result: SafetyResult, config: Dict[str, Any], duplicate: bool = False) -> SafetyDiagnosis:
    """Classify measured data using configured thresholds and select one mutation."""
    thresholds = config["safety"]
    critical = float(thresholds["critical_ttc_threshold_s"])
    near_critical = float(thresholds["near_critical_ttc_threshold_s"])
    if not result.valid or not result.simulation_completed:
        return SafetyDiagnosis("INVALID", result.primary_issue or "invalid_execution", "simulation_duration_s", "increase", "The scenario was invalid or the simulation did not complete; increase the execution window before retrying.")
    if duplicate:
        ttc = result.min_ttc_s
        safety_class = (
            "CRITICAL" if result.collision or (ttc is not None and ttc < critical)
            else "NEAR_CRITICAL" if ttc is not None and ttc < near_critical
            else "NON_CRITICAL"
        )
        return SafetyDiagnosis(safety_class, "redundant_scenario", "npc_speed_kmh", "increase", "The scenario is redundant in recent parameter space; change NPC speed to explore a different interaction dimension.")
    if result.collision:
        return SafetyDiagnosis("CRITICAL", "collision", "initial_distance_m", "increase", "A collision was measured; explore a nearby, slightly less severe initial distance to test failure robustness.")
    if result.min_ttc_s is not None and result.min_ttc_s < critical:
        dimension = "initial_distance_m" if result.min_distance_m is not None and result.min_distance_m <= float(thresholds["small_distance_threshold_m"]) else "npc_speed_kmh"
        return SafetyDiagnosis("CRITICAL", "low_ttc", dimension, "increase", "Measured TTC is below the configured critical threshold; change the interaction parameter indicated by minimum distance.")
    if result.min_ttc_s is not None and result.min_ttc_s < near_critical:
        dimension = "initial_distance_m" if result.min_distance_m is not None and result.min_distance_m <= float(thresholds["small_distance_threshold_m"]) else "cut_in_time_s"
        return SafetyDiagnosis("NEAR_CRITICAL", "low_ttc", dimension, "decrease", "Measured TTC is between configured thresholds; make a local severity increase in the parameter indicated by the interaction geometry.")
    return SafetyDiagnosis("NON_CRITICAL", "high_ttc", "initial_distance_m", "decrease", "The measured TTC is outside the near-critical region; increase interaction severity with a bounded distance reduction.")
