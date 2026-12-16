from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys

import joblib
import numpy
import sklearn
import yaml

root = Path(__file__).resolve().parents[1]
if str(root) not in sys.path:
    sys.path.insert(0, str(root))

from ml.datasets.cmapss import load_fd001
from ml.prognostics.baseline import train_fd001_baseline


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> None:
    data_dir = root / "data" / "external" / "cmapss"
    config_path = root / "research" / "configs" / "cmapss_fd001.yaml"
    config = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    if config["split"]["strategy"] != "engine_holdout":
        raise ValueError("the FD001 baseline requires the configured engine_holdout split")
    if config["rul_target"]["type"] != "piecewise_linear":
        raise ValueError("the FD001 baseline requires a piecewise_linear RUL target")
    dataset = load_fd001(data_dir)
    model_config = config["model"]
    if model_config["estimator"] != "HistGradientBoostingRegressor":
        raise ValueError("unsupported FD001 baseline estimator")
    if model_config["early_stopping"] is not False:
        raise ValueError("early stopping must remain disabled for this reproducible baseline")
    model, metadata = train_fd001_baseline(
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
    )

    artifact_path = root / "models" / "rul" / "cmapss_fd001_baseline.joblib"
    metadata_path = root / "models" / "metadata" / "cmapss_fd001_baseline.json"
    result_path = root / "research" / "results" / "cmapss_fd001_baseline.json"
    artifact_path.parent.mkdir(parents=True, exist_ok=True)
    metadata_path.parent.mkdir(parents=True, exist_ok=True)
    result_path.parent.mkdir(parents=True, exist_ok=True)

    joblib.dump(model, artifact_path)
    metadata["created_at"] = datetime.now(timezone.utc).isoformat()
    metadata["software"] = {
        "joblib": joblib.__version__,
        "numpy": numpy.__version__,
        "scikit_learn": sklearn.__version__,
    }
    metadata["protocol_config"] = {
        "path": str(config_path.relative_to(root)).replace("\\", "/"),
        "sha256": sha256(config_path),
    }
    metadata["artifact"] = {
        "path": str(artifact_path.relative_to(root)).replace("\\", "/"),
        "format": "joblib",
        "sha256": sha256(artifact_path),
    }
    metadata["dataset_checksums"] = {
        name: sha256(data_dir / name)
        for name in ("train_FD001.txt", "test_FD001.txt", "RUL_FD001.txt")
    }

    for path in (metadata_path, result_path):
        path.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(metadata, indent=2))


if __name__ == "__main__":
    main()
