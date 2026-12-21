"""Strict cut-in scenario schema."""
from __future__ import annotations

from typing_extensions import Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class CutInScenario(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)
    scenario_id: str = Field(default_factory=lambda: str(uuid4()))
    scenario_type: Literal["cut_in"] = "cut_in"
    ego_speed_kmh: float = Field(ge=20, le=60)
    npc_speed_kmh: float = Field(ge=15, le=60)
    initial_distance_m: float = Field(ge=5, le=40)
    ego_lane: int = Field(default=1)
    npc_lane: int = Field(default=2)
    cut_in_time_s: float = Field(ge=2, le=8)
    traffic_density: Literal["low", "medium", "high"]
    weather: Literal["clear", "cloudy", "wet"]
    simulation_duration_s: float = Field(ge=10, le=20)

    @field_validator("scenario_id")
    @classmethod
    def nonempty_id(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("scenario_id must not be empty")
        return value

    @model_validator(mode="after")
    def validate_lanes_and_timing(self) -> "CutInScenario":
        if self.ego_lane == self.npc_lane:
            raise ValueError("ego_lane and npc_lane must differ")
        if self.cut_in_time_s >= self.simulation_duration_s:
            raise ValueError("cut_in_time_s must be before simulation end")
        return self
