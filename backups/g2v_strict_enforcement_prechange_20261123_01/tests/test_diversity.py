import pandas as pd
from src.analysis.metrics import diversity
from src.config_loader import load_config


def test_empty_diversity_is_zero() -> None:
    assert diversity(pd.DataFrame(), load_config()) == 0.0
