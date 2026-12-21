"""Scenario parsing and validation."""
from __future__ import annotations

import json
from typing import Any, Dict, Union

from pydantic import ValidationError

from .schema import CutInScenario


def validate_scenario(payload: Union[Dict[str, Any], str]) -> CutInScenario:
    data = json.loads(payload) if isinstance(payload, str) else payload
    if not isinstance(data, dict):
        raise ValueError("Scenario payload must be a JSON object")
    return CutInScenario.model_validate(data)


def validation_error_text(error: Union[ValidationError, Exception]) -> str:
    return str(error)
