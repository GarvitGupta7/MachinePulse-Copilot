from __future__ import annotations
import numpy as np
import pandas as pd


def engine_holdout_split(frame: pd.DataFrame, validation_fraction: float = 0.2, seed: int = 42) -> tuple[pd.DataFrame, pd.DataFrame]:
    if not 0 < validation_fraction < 1:
        raise ValueError("validation_fraction must be between 0 and 1")
    units = np.array(sorted(frame["unit_id"].unique()))
    if len(units) < 2:
        raise ValueError("at least two engines are required for a holdout split")
    rng = np.random.default_rng(seed)
    shuffled = rng.permutation(units)
    n_val = max(1, int(round(len(units) * validation_fraction)))
    n_val = min(n_val, len(units) - 1)
    val_units = set(shuffled[:n_val].tolist())
    train = frame[~frame["unit_id"].isin(val_units)].copy()
    validation = frame[frame["unit_id"].isin(val_units)].copy()
    return train, validation
