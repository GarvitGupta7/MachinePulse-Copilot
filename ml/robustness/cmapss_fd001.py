from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Callable

import numpy as np

from ml.datasets.cmapss import load_fd001
from ml.evaluation.rul import rul_metrics
from ml.prognostics.rul import build_test_targets

SEED = 42
NOISE_LEVELS = (0.1, 0.25, 0.5)
BIAS_LEVELS = (0.1, 0.25, 0.5)
MISSING_LEVELS = (0.05, 0.15, 0.3)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _score(model, features: np.ndarray, targets: np.ndarray, cap_cycles: int) -> dict[str, float]:
    predictions = np.clip(model.predict(features), 0.0, float(cap_cycles))
    return rul_metrics(targets, predictions)


def run_fd001_robustness(
    project_root: Path,
    model,
    metadata: dict,
    progress_callback: Callable[[dict], None] | None = None,
) -> dict:
    test_names = [
        *(f"Gaussian sensor noise ({level:.0%} of train standard deviation)" for level in NOISE_LEVELS),
        *(f"Sensor offset ({level:.0%} of train standard deviation)" for level in BIAS_LEVELS),
        *(f"Random sensor missingness ({level:.0%} of channels, median-imputed)" for level in MISSING_LEVELS),
    ]
    test_states = [{"name": name, "status": "pending"} for name in test_names]

    def report(percent: int, stage: str, tests: list[dict]) -> None:
        if progress_callback is not None:
            progress_callback({"percent": percent, "stage": stage, "checks": tests})

    report(5, "Verifying the registered model and FD001 dataset", [
        {"name": "Clean FD001 baseline", "status": "pending"},
        *test_states,
    ])
    data_dir = project_root / "data" / "external" / "cmapss"
    dataset = load_fd001(data_dir)
    expected_checksums = metadata.get("dataset_checksums", {})
    actual_checksums = {
        name: _sha256(data_dir / name)
        for name in ("train_FD001.txt", "test_FD001.txt", "RUL_FD001.txt")
    }
    if expected_checksums and actual_checksums != expected_checksums:
        raise ValueError("installed FD001 files do not match the registered model dataset checksums")

    feature_columns = metadata["features"]
    sensor_columns = [name for name in feature_columns if name.startswith("sensor_")]
    sensor_indices = [feature_columns.index(name) for name in sensor_columns]
    train_sensor_values = dataset.train[sensor_columns].to_numpy(dtype=float)
    sensor_scales = np.nan_to_num(np.std(train_sensor_values, axis=0), nan=1.0)
    sensor_scales[sensor_scales == 0] = 1.0
    sensor_medians = np.median(train_sensor_values, axis=0)

    final_rows = (
        dataset.test.sort_values(["unit_id", "cycle"])
        .groupby("unit_id", sort=True)
        .tail(1)
        .sort_values("unit_id")
    )
    targets = build_test_targets(dataset.test, dataset.test_rul)["rul"].clip(
        upper=int(metadata["target_cap_cycles"])
    ).to_numpy(dtype=float)
    baseline_features = final_rows[feature_columns].to_numpy(dtype=float)
    cap_cycles = int(metadata["target_cap_cycles"])
    report(15, "Scoring the clean FD001 test baseline", [
        {"name": "Clean FD001 baseline", "status": "running"},
        *test_states,
    ])
    baseline_metrics = _score(model, baseline_features, targets, cap_cycles)
    report(20, "Running fixed-seed sensor corruption scenarios", [
        {"name": "Clean FD001 baseline", "status": "passed", **baseline_metrics},
        *test_states,
    ])
    scenarios = []
    scenario_index = 0

    def append_scenario(name: str, perturbation: str, level: float, features: np.ndarray) -> None:
        nonlocal scenario_index
        test_states[scenario_index] = {"name": name, "status": "running"}
        report(
            20 + int(75 * scenario_index / len(test_names)),
            f"Running scenario {scenario_index + 1} of {len(test_names)}",
            [{"name": "Clean FD001 baseline", "status": "passed", **baseline_metrics}, *test_states],
        )
        metrics = _score(model, features, targets, cap_cycles)
        scenarios.append({
            "name": name,
            "perturbation": perturbation,
            "level": level,
            **metrics,
            "delta_mae": metrics["mae"] - baseline_metrics["mae"],
            "delta_rmse": metrics["rmse"] - baseline_metrics["rmse"],
        })
        scenario_index += 1
        test_states[scenario_index - 1] = {
            "name": name,
            "status": "passed",
            **metrics,
            "delta_mae": metrics["mae"] - baseline_metrics["mae"],
            "delta_rmse": metrics["rmse"] - baseline_metrics["rmse"],
        }
        report(
            20 + int(75 * scenario_index / len(test_names)),
            f"Completed scenario {scenario_index} of {len(test_names)}",
            [{"name": "Clean FD001 baseline", "status": "passed", **baseline_metrics}, *test_states],
        )

    for level in NOISE_LEVELS:
        features = baseline_features.copy()
        rng = np.random.default_rng(SEED + int(level * 100))
        features[:, sensor_indices] += rng.normal(
            0.0,
            sensor_scales * level,
            size=(len(features), len(sensor_indices)),
        )
        append_scenario(
            f"Gaussian sensor noise ({level:.0%} of train standard deviation)",
            "gaussian_noise",
            level,
            features,
        )

    bias_direction = np.where(np.arange(len(sensor_indices)) % 2 == 0, 1.0, -1.0)
    for level in BIAS_LEVELS:
        features = baseline_features.copy()
        features[:, sensor_indices] += sensor_scales * level * bias_direction
        append_scenario(
            f"Sensor offset ({level:.0%} of train standard deviation)",
            "sensor_offset",
            level,
            features,
        )

    for level in MISSING_LEVELS:
        features = baseline_features.copy()
        rng = np.random.default_rng(SEED + 1000 + int(level * 100))
        missing_count = max(1, int(round(len(sensor_indices) * level)))
        for row_index in range(len(features)):
            missing = rng.choice(sensor_indices, size=missing_count, replace=False)
            for feature_index in missing:
                sensor_index = sensor_indices.index(feature_index)
                features[row_index, feature_index] = sensor_medians[sensor_index]
        append_scenario(
            f"Random sensor missingness ({level:.0%} of channels, median-imputed)",
            "sensor_missingness",
            level,
            features,
        )

    return {
        "task": metadata["task"],
        "model_id": metadata["model_id"],
        "dataset": metadata["dataset"],
        "scope": (
            "Synthetic sensor corruptions on the official FD001 test engines only; "
            "not motor telemetry validation."
        ),
        "seed": SEED,
        "engines": int(len(targets)),
        "baseline_metrics": baseline_metrics,
        "scenarios": scenarios,
        "provenance": {
            "dataset_checksums": actual_checksums,
            "model_artifact_sha256": metadata["artifact"]["sha256"],
            "sensor_feature_count": len(sensor_indices),
            "method": (
                "Gaussian noise and alternating signed sensor offsets are scaled by "
                "training-set sensor standard deviation. Missing sensor values are "
                "replaced with the corresponding training-set median."
            ),
        },
    }
