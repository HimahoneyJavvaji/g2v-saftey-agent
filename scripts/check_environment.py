"""Print PASS/FAIL checks without launching an experiment."""
from __future__ import annotations

import importlib
import sys
from pathlib import Path
from urllib.request import urlopen

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.carla_sim.connection import connect
from src.config_loader import load_config


def check(name: str, fn) -> None:
    try:
        value = fn()
        print(f"PASS {name}: {value}")
    except Exception as exc:
        print(f"FAIL {name}: {exc}")


def main() -> None:
    config = load_config()
    print(f"Python: {sys.version.split()[0]}")
    for module in ("numpy", "pandas", "matplotlib", "pydantic", "carla"):
        check(f"Python package {module}", lambda module=module: importlib.import_module(module).__name__)
    try:
        importlib.import_module("ollama")
        check("Python package ollama", lambda: "ollama")
    except Exception:
        print("WARN Python package ollama: not installed; using raw HTTP API fallback")
    check("Ollama server", lambda: urlopen(config["ollama"]["host"] + "/api/tags", timeout=3).status)
    check("CARLA server", lambda: connect(config).get_server_version())
    try:
        import ollama  # type: ignore
        check("Llama model", lambda: [tag["name"] for tag in ollama.Client(host=config["ollama"]["host"]).list().get("models", [])])
    except Exception as exc:
        print(f"WARN Llama model detection via Python client skipped: {exc}")
        check("Llama model", lambda: urlopen(config["ollama"]["host"] + "/api/tags", timeout=3).read().decode("utf-8"))


if __name__ == "__main__":
    main()
