from pathlib import Path

import numpy as np
import pandas as pd

from ml.prognostics.baseline import FEATURE_COLUMNS
from ml.datasets.cmapss import CMAPSS_COLUMNS
from ml.robustness.cmapss_fd001 import run_fd001_robustness


class SensorSensitiveModel:
    def predict(self, features):
        return 30.0 + features[:, FEATURE_COLUMNS.index("sensor_1")] * 0.1


def _frame(units: list[tuple[int, int]]) -> pd.DataFrame:
    rows = []
    for unit_id, max_cycle in units:
        for cycle in range(1, max_cycle + 1):
            rows.append([
                unit_id,
                cycle,
                0.1,
                0.2,
                100.0,
                *[float(unit_id + cycle + index) for index in range(21)],
            ])
    return pd.DataFrame(rows, columns=CMAPSS_COLUMNS)


def test_fd001_robustness_scenarios_are_deterministic(tmp_path: Path):
    data_dir = tmp_path / "data" / "external" / "cmapss"
    data_dir.mkdir(parents=True)
    _frame([(1, 4), (2, 5), (3, 4)]).to_csv(
        data_dir / "train_FD001.txt", sep=" ", header=False, index=False
    )
    _frame([(1, 3), (2, 4)]).to_csv(
        data_dir / "test_FD001.txt", sep=" ", header=False, index=False
    )
    pd.Series([5, 7]).to_csv(
        data_dir / "RUL_FD001.txt", sep=" ", header=False, index=False
    )
    metadata = {
        "features": FEATURE_COLUMNS,
        "target_cap_cycles": 125,
        "dataset_checksums": {},
        "artifact": {"sha256": "test-checksum"},
        "model_id": "test-rul-model",
        "task": "remaining useful life regression",
        "dataset": "NASA C-MAPSS FD001",
    }

    progress_updates = []
    first = run_fd001_robustness(
        tmp_path,
        SensorSensitiveModel(),
        metadata,
        progress_callback=progress_updates.append,
    )
    second = run_fd001_robustness(tmp_path, SensorSensitiveModel(), metadata)

    assert len(first["scenarios"]) == 9
    assert first["scenarios"] == second["scenarios"]
    assert first["engines"] == 2
    assert all("delta_mae" in scenario and "delta_rmse" in scenario for scenario in first["scenarios"])
    assert first["scope"].endswith("not motor telemetry validation.")
    assert len(progress_updates[-1]["checks"]) == 10
    assert all(check["status"] == "passed" for check in progress_updates[-1]["checks"])
    assert progress_updates[-1]["percent"] == 95
    assert any(
        check["status"] == "running"
        for update in progress_updates
        for check in update["checks"]
    )
