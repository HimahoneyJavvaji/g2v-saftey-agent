"""Lazy CARLA import and connection handling."""
from __future__ import annotations

from typing import Any, Dict


class CarlaUnavailableError(RuntimeError):
    pass


def import_carla() -> Any:
    try:
        import carla
    except ImportError as exc:
        raise CarlaUnavailableError("CARLA Python API is unavailable. Install the API matching the running CARLA server.") from exc
    return carla


def connect(config: Dict[str, Any]) -> Any:
    carla = import_carla()
    client = carla.Client(config["carla"]["host"], int(config["carla"]["port"]))
    client.set_timeout(float(config["carla"]["timeout_seconds"]))
    try:
        client.get_server_version()
    except Exception as exc:
        raise CarlaUnavailableError(f"CARLA server connection failed: {exc}") from exc
    return client
