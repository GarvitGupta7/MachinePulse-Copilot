from __future__ import annotations
import pandas as pd


def add_train_rul(frame: pd.DataFrame) -> pd.DataFrame:
    result = frame.copy()
    max_cycles = result.groupby("unit_id")["cycle"].transform("max")
    result["rul"] = (max_cycles - result["cycle"]).astype(int)
    return result


def add_piecewise_rul(frame: pd.DataFrame, cap: int = 125) -> pd.DataFrame:
    if cap <= 0:
        raise ValueError("RUL cap must be positive")
    result = add_train_rul(frame)
    result["rul_piecewise"] = result["rul"].clip(upper=cap)
    return result


def build_test_targets(test: pd.DataFrame, final_rul: pd.Series) -> pd.DataFrame:
    units = sorted(test["unit_id"].unique())
    if len(units) != len(final_rul):
        raise ValueError("final RUL vector must have one value per test unit")
    return pd.DataFrame({"unit_id": units, "rul": final_rul.to_numpy(dtype=int)})
