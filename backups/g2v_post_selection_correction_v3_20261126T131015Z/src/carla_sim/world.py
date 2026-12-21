"""World settings lifecycle."""
from __future__ import annotations

from typing import Any


def map_names_match(current_name: str, requested_name: str) -> bool:
    """Compare CARLA map names with short configured town names."""
    current = current_name.replace("\\", "/").rstrip("/").split("/")[-1]
    requested = requested_name.replace("\\", "/").rstrip("/").split("/")[-1]
    return current == requested


def wait_for_world_ready(world: Any) -> Any:
    """Wait for one server tick before changing settings on a loaded world."""
    settings = world.get_settings()
    if not settings.synchronous_mode:
        world.wait_for_tick()
    return world.get_snapshot()


class WorldSettingsGuard:
    def __init__(self, world: Any, fixed_delta_seconds: float) -> None:
        self.world = world
        self.original = world.get_settings()
        self.settings = world.get_settings()
        self.settings.synchronous_mode = True
        self.settings.fixed_delta_seconds = fixed_delta_seconds

    def __enter__(self) -> Any:
        self.world.apply_settings(self.settings)
        return self.world

    def __exit__(self, exc_type: Any, exc: Any, traceback: Any) -> None:
        self.world.apply_settings(self.original)
