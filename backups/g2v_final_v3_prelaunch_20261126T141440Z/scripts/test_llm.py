from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.config_loader import load_config
from src.llm.client import OllamaClient
from src.scenario.llm_generator import LLMGenerator


def main() -> None:
    config = load_config(); scenario = LLMGenerator(OllamaClient(config["ollama"]["host"], config["ollama"]["model"]), config).generate(); print(scenario.model_dump_json(indent=2))


if __name__ == "__main__":
    main()
