from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Callable

import yaml

from ml.datasets.cmapss import load_fd001
from ml.prognostics.baseline import train_fd001_baseline


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def run_fd001_experiment(
    project_root: Path,
    progress_callback: Callable[[dict], None] | None = None,
) -> dict:
    def report(percent: int, stage: str, checks: list[dict]) -> None:
        if progress_callback is not None:
            progress_callback({"percent": percent, "stage": stage, "checks": checks})

    data_dir = project_root / "data" / "external" / "cmapss"
    config_path = project_root / "research" / "configs" / "cmapss_fd001.yaml"
    report(5, "Checking the FD001 protocol and dataset", [
        {"name": "Protocol and dataset integrity", "status": "running"},
        {"name": "Engine-held-out validation", "status": "pending"},
        {"name": "Official FD001 test evaluation", "status": "pending"},
    ])
    config = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    if config["split"]["strategy"] != "engine_holdout":
        raise ValueError("the FD001 baseline requires the configured engine_holdout split")
    if config["rul_target"]["type"] != "piecewise_linear":
        raise ValueError("the FD001 baseline requires a piecewise_linear RUL target")
    if config["model"]["estimator"] != "HistGradientBoostingRegressor":
        raise ValueError("unsupported FD001 baseline estimator")
    if config["model"]["early_stopping"] is not False:
        raise ValueError("early stopping must remain disabled for this reproducible baseline")

    dataset = load_fd001(data_dir)
    checks = [
        {"name": "Protocol and dataset integrity", "status": "passed"},
        {"name": "Engine-held-out validation", "status": "running"},
        {"name": "Official FD001 test evaluation", "status": "pending"},
    ]
    report(20, "Training and validating on held-out engines", checks)

    def training_progress(stage: str) -> None:
        nonlocal checks
        if stage == "validation_scored":
            checks = [
                {"name": "Protocol and dataset integrity", "status": "passed"},
                {"name": "Engine-held-out validation", "status": "passed"},
                {"name": "Official FD001 test evaluation", "status": "running"},
            ]
            report(65, "Evaluating the official FD001 test engines", checks)
        elif stage == "official_test_scored":
            checks = [
                {"name": "Protocol and dataset integrity", "status": "passed"},
                {"name": "Engine-held-out validation", "status": "passed"},
                {"name": "Official FD001 test evaluation", "status": "passed"},
            ]
            report(95, "Finalizing benchmark metrics and provenance", checks)

    model_config = config["model"]
    _, metadata = train_fd001_baseline(
        dataset.train,
        dataset.test,
        dataset.test_rul,
        validation_fraction=float(config["split"]["validation_fraction"]),
        seed=int(config["split"]["seed"]),
        cap_cycles=int(config["rul_target"]["cap_cycles"]),
        observed_fractions=tuple(config["validation"]["observed_life_fractions"]),
        learning_rate=float(model_config["learning_rate"]),
        max_iter=int(model_config["max_iter"]),
        max_leaf_nodes=int(model_config["max_leaf_nodes"]),
        l2_regularization=float(model_config["l2_regularization"]),
        progress_callback=training_progress,
    )
    return {
        "task": metadata["task"],
        "model_id": metadata["model_id"],
        "domain": metadata["domain"],
        "dataset": metadata["dataset"],
        "status": metadata["status"],
        "scope": "NASA C-MAPSS FD001 turbofan benchmark only; not motor telemetry validation.",
        "training": metadata["training"],
        "split": metadata["split"],
        "validation_metrics": metadata["validation_metrics"],
        "official_test_metrics": metadata["official_test_metrics"],
        "provenance": {
            "protocol_path": str(config_path.relative_to(project_root)).replace("\\", "/"),
            "protocol_sha256": _sha256(config_path),
            "dataset_checksums": {
                name: _sha256(data_dir / name)
                for name in ("train_FD001.txt", "test_FD001.txt", "RUL_FD001.txt")
            },
            "model_artifact_modified": False,
        },
    }
