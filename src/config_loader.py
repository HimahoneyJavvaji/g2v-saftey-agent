"""Configuration loading and experiment artifact helpers."""
from __future__ import annotations

import copy
import json
import shutil
import sys
import platform
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional, Union

try:
    from importlib import metadata as importlib_metadata
except ImportError:  # pragma: no cover
    import importlib_metadata

import yaml


def load_config(path: Union[str, Path] = "config/config.yaml") -> Dict[str, Any]:
    with Path(path).open(encoding="utf-8") as handle:
        config = yaml.safe_load(handle)
    if not isinstance(config, dict):
        raise ValueError("Configuration root must be a mapping")
    validate_seed_groups(config)
    validate_attempt_ceiling(config)
    return config


def validate_attempt_ceiling(config: Dict[str, Any]) -> Optional[int]:
    experiment = config.get("experiment", {})
    ceiling = experiment.get("max_attempts_per_method_seed")
    if ceiling is None:
        return None

    ceiling = int(ceiling)
    if ceiling < 1:
        raise ValueError("max_attempts_per_method_seed must be positive")

    default_runs = int(experiment.get("default_runs", 0))
    if default_runs < 1 or default_runs > ceiling:
        raise ValueError(
            "experiment.default_runs must be between 1 and the configured "
            "attempt ceiling ({})".format(ceiling)
        )

    target_completed = experiment.get("target_completed")
    if target_completed is not None and int(target_completed) > ceiling:
        raise ValueError(
            "experiment.target_completed cannot exceed the configured "
            "attempt ceiling ({})".format(ceiling)
        )
    return ceiling


def seed_range(start: int, end: int) -> set:
    return set(range(int(start), int(end) + 1))


def validate_seed_groups(config: Dict[str, Any]) -> Dict[str, set]:
    roles = config.get("seed_roles")
    if roles is None:
        return {}
    named = {}
    for name in ("development", "pilot", "holdout", "final_v3"):
        values = roles.get(name, [])
        if isinstance(values, list):
            parsed = set(int(value) for value in values)
        elif isinstance(values, dict) and "range" in values:
            bounds = values["range"]
            parsed = seed_range(bounds[0], bounds[1])
        else:
            raise ValueError("Invalid seed role configuration for: {}".format(name))
        named[name] = parsed

    for left_name, left in named.items():
        for right_name, right in named.items():
            if left_name < right_name:
                overlap = left.intersection(right)
                if overlap:
                    raise ValueError(
                        "Seed groups overlap for {} and {}: {}".format(
                            left_name, right_name, sorted(overlap)
                        )
                    )
    return named


def validate_experiment_seed(config: Dict[str, Any], master_seed: int, experiment_role: str) -> None:
    groups = validate_seed_groups(config)
    if not groups:
        return
    master_seed = int(master_seed)
    experiment_role = str(experiment_role).strip().lower()
    if experiment_role not in {
        "development",
        "pilot",
        "holdout",
        "final_v3",
    }:
        raise ValueError(
            "experiment_role must be development, pilot, holdout, or final_v3"
        )

    memberships = [name for name, seeds in groups.items() if master_seed in seeds]
    if len(memberships) != 1:
        raise ValueError(
            "Master seed {} must belong to exactly one configured seed group; found {}".format(
                master_seed, memberships
            )
        )
    actual_role = memberships[0]
    if actual_role != experiment_role:
        raise ValueError(
            "Master seed {} belongs to {} seeds but experiment role is {}".format(
                master_seed, actual_role, experiment_role
            )
        )

    if experiment_role == "holdout":
        freeze = config.get("holdout_protection", {})
        if not bool(freeze.get("freeze_before_holdout", False)):
            raise ValueError("Holdout experiments require holdout freeze protection")


def make_experiment_id() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def prepare_experiment(config: Dict[str, Any], experiment_id: str, source: str = "config/config.yaml") -> Path:
    root = Path("results")
    for folder in ("raw", "processed", "figures", "logs"):
        (root / folder).mkdir(parents=True, exist_ok=True)
    experiment_root = root / "raw" / experiment_id
    experiment_root.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, experiment_root / "config.yaml")
    package_versions = {}
    for package in ("numpy", "pandas", "matplotlib", "pydantic", "scipy", "ollama", "carla", "PyYAML"):
        try:
            package_versions[package] = importlib_metadata.version(package)
        except importlib_metadata.PackageNotFoundError:
            package_versions[package] = "not-installed-or-not-discoverable"
    metadata_payload = {
        "experiment_id": experiment_id,
        "config": copy.deepcopy(config),
        "runtime": {
            "python_version": sys.version,
            "platform": platform.platform(),
            "package_versions": package_versions,
        },
    }
    with (experiment_root / "metadata.json").open("w", encoding="utf-8") as handle:
        json.dump(metadata_payload, handle, indent=2, allow_nan=False)
    return experiment_root
