from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
import pandas as pd

CMAPSS_COLUMNS = [
    "unit_id", "cycle", "setting_1", "setting_2", "setting_3",
    *[f"sensor_{i}" for i in range(1, 22)],
]

@dataclass(frozen=True)
class CMAPSSDataset:
    train: pd.DataFrame
    test: pd.DataFrame
    test_rul: pd.Series


def _read_trajectory(path: Path) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"C-MAPSS file not found: {path}")
    frame = pd.read_csv(path, sep=r"\s+", header=None, names=CMAPSS_COLUMNS)
    validate_cmapss_frame(frame)
    return frame


def validate_cmapss_frame(frame: pd.DataFrame) -> None:
    if list(frame.columns) != CMAPSS_COLUMNS:
        raise ValueError("C-MAPSS trajectory must contain the canonical 26 columns")
    if frame.empty:
        raise ValueError("C-MAPSS trajectory is empty")
    if frame.isna().any().any():
        raise ValueError("C-MAPSS trajectory contains missing values")
    if (frame["unit_id"] <= 0).any() or (frame["cycle"] <= 0).any():
        raise ValueError("unit_id and cycle must be positive")
    if frame.duplicated(["unit_id", "cycle"]).any():
        raise ValueError("duplicate unit/cycle observations detected")
    monotonic = frame.groupby("unit_id")["cycle"].apply(lambda s: s.is_monotonic_increasing).all()
    if not monotonic:
        raise ValueError("cycles must be monotonic within each unit")


def load_fd001(root: str | Path) -> CMAPSSDataset:
    root = Path(root)
    train = _read_trajectory(root / "train_FD001.txt")
    test = _read_trajectory(root / "test_FD001.txt")
    rul_path = root / "RUL_FD001.txt"
    if not rul_path.exists():
        raise FileNotFoundError(f"C-MAPSS RUL file not found: {rul_path}")
    test_rul = pd.read_csv(rul_path, sep=r"\s+", header=None).iloc[:, 0].astype(int)
    if len(test_rul) != test["unit_id"].nunique():
        raise ValueError("RUL_FD001 length does not match number of test units")
    return CMAPSSDataset(train=train, test=test, test_rul=test_rul)
