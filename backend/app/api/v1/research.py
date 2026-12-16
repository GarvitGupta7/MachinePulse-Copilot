from __future__ import annotations

from datetime import datetime, timezone
from functools import lru_cache
import hashlib
import json
import math
from pathlib import Path
import sys
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from pydantic import BaseModel, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.deps import get_db
from app.db.session import SessionLocal
from app.domain.research import ResearchRun

router = APIRouter(prefix="/research", tags=["research"])

PROJECT_ROOT = Path(__file__).resolve().parents[4]
REGISTRY_PATH = PROJECT_ROOT / "models" / "metadata" / "cmapss_fd001_baseline.json"
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ml.experiments.cmapss_fd001 import run_fd001_experiment
from ml.robustness.cmapss_fd001 import run_fd001_robustness


class CmapssPredictionRequest(BaseModel):
    features: dict[str, float]

    @field_validator("features")
    @classmethod
    def finite_features(cls, values: dict[str, float]) -> dict[str, float]:
        if any(not math.isfinite(value) for value in values.values()):
            raise ValueError("features must be finite numbers")
        return values


def _read_metadata() -> dict | None:
    if not REGISTRY_PATH.exists():
        return None
    try:
        return json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise HTTPException(500, "benchmark model registry metadata could not be read") from exc


def _artifact_path(metadata: dict) -> Path:
    artifact = metadata.get("artifact", {}).get("path")
    if not isinstance(artifact, str):
        raise HTTPException(503, "benchmark model artifact path is missing")
    path = (PROJECT_ROOT / artifact).resolve()
    if not path.is_relative_to(PROJECT_ROOT.resolve()):
        raise HTTPException(503, "benchmark model artifact path is invalid")
    if not path.is_file():
        raise HTTPException(503, "benchmark model artifact is not installed")
    return path


def _registered_model(metadata: dict):
    artifact_path = _artifact_path(metadata)
    software = metadata.get("software", {})
    expected_versions = {
        "scikit_learn": software.get("scikit_learn"),
        "joblib": software.get("joblib"),
        "numpy": software.get("numpy"),
    }
    if any(not isinstance(version, str) for version in expected_versions.values()):
        raise HTTPException(503, "benchmark model runtime versions are missing")
    artifact_hash = metadata.get("artifact", {}).get("sha256")
    if not isinstance(artifact_hash, str):
        raise HTTPException(503, "benchmark model checksum is missing")
    return _load_model(
        str(artifact_path),
        artifact_hash,
        expected_versions["scikit_learn"],
        expected_versions["joblib"],
        expected_versions["numpy"],
    )


@lru_cache(maxsize=1)
def _load_model(
    artifact_path: str,
    expected_hash: str,
    expected_sklearn_version: str,
    expected_joblib_version: str,
    expected_numpy_version: str,
):
    path = Path(artifact_path)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if digest != expected_hash:
        raise HTTPException(503, "benchmark model artifact checksum does not match registry metadata")
    try:
        import sklearn
        import joblib
        import numpy
    except (ImportError, OSError, ValueError) as exc:
        raise HTTPException(503, "benchmark model runtime dependencies are unavailable") from exc
    if sklearn.__version__ != expected_sklearn_version:
        raise HTTPException(503, "installed scikit-learn version does not match the model metadata")
    if joblib.__version__ != expected_joblib_version:
        raise HTTPException(503, "installed joblib version does not match the model metadata")
    if numpy.__version__ != expected_numpy_version:
        raise HTTPException(503, "installed NumPy version does not match the model metadata")
    try:
        return joblib.load(path)
    except (ImportError, OSError, ValueError) as exc:
        raise HTTPException(503, "benchmark model artifact could not be loaded") from exc


@router.get("/models")
def list_models() -> list[dict]:
    metadata = _read_metadata()
    if metadata is None:
        return []
    artifact = metadata.get("artifact", {}).get("path")
    artifact_available = (
        isinstance(artifact, str)
        and (PROJECT_ROOT / artifact).resolve().is_file()
    )
    return [{**metadata, "artifact_available": artifact_available}]


def _serialize_run(run: ResearchRun) -> dict:
    return {
        "run_id": run.run_id,
        "run_type": run.run_type,
        "created_at": run.created_at.isoformat(),
        "status": run.status,
        "progress": run.progress,
        "error": run.error,
        "result": run.result if run.status == "completed" else None,
    }


@router.get("/runs")
def list_runs(
    run_type: Literal["experiment", "robustness"] | None = Query(None),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> list[dict]:
    statement = select(ResearchRun).order_by(ResearchRun.created_at.desc()).limit(limit)
    if run_type is not None:
        statement = statement.where(ResearchRun.run_type == run_type)
    return [_serialize_run(run) for run in db.scalars(statement)]


def execute_fd001_experiment(progress_callback=None) -> dict:
    try:
        return run_fd001_experiment(PROJECT_ROOT, progress_callback)
    except FileNotFoundError as exc:
        raise HTTPException(503, str(exc)) from exc


def execute_fd001_robustness(progress_callback=None) -> dict:
    metadata = _read_metadata()
    if metadata is None:
        raise HTTPException(503, "benchmark model registry metadata is not installed")
    model = _registered_model(metadata)
    try:
        return run_fd001_robustness(PROJECT_ROOT, model, metadata, progress_callback)
    except FileNotFoundError as exc:
        raise HTTPException(503, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc


def _update_run(
    run_id: str,
    *,
    status: str | None = None,
    progress: dict | None = None,
    result: dict | None = None,
    error: str | None = None,
) -> None:
    with SessionLocal() as db:
        run = db.get(ResearchRun, run_id)
        if run is None:
            raise RuntimeError(f"research run {run_id} no longer exists")
        if status is not None:
            run.status = status
        if progress is not None:
            run.progress = progress
        if result is not None:
            run.result = result
        run.error = error
        db.commit()


def _execute_research_run(run_id: str, run_type: str) -> None:
    latest_progress: dict = {"percent": 0, "stage": "Starting", "checks": []}

    def report(progress: dict) -> None:
        nonlocal latest_progress
        latest_progress = progress
        _update_run(run_id, status="running", progress=progress)

    _update_run(run_id, status="running", progress=latest_progress)
    try:
        result = (
            execute_fd001_experiment(report)
            if run_type == "experiment"
            else execute_fd001_robustness(report)
        )
    except Exception as exc:
        _update_run(run_id, status="failed", error=str(exc)[:2000])
        raise
    _update_run(
        run_id,
        status="completed",
        progress={**latest_progress, "percent": 100, "stage": "Completed"},
        result=result,
        error=None,
    )


def _create_run(run_type: str, background_tasks: BackgroundTasks, db: Session) -> dict:
    run = ResearchRun(
        run_id=str(uuid4()),
        run_type=run_type,
        created_at=datetime.now(timezone.utc),
        status="queued",
        progress={"percent": 0, "stage": "Queued", "checks": []},
        result={},
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    background_tasks.add_task(_execute_research_run, run.run_id, run_type)
    return _serialize_run(run)


@router.post("/experiments/run", status_code=202)
def create_fd001_experiment(
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
) -> dict:
    return _create_run("experiment", background_tasks, db)


@router.post("/robustness/run", status_code=202)
def create_fd001_robustness_run(
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
) -> dict:
    return _create_run("robustness", background_tasks, db)


@router.post("/models/{model_id}/predict")
def predict(model_id: str, request: CmapssPredictionRequest) -> dict:
    metadata = _read_metadata()
    if metadata is None or metadata.get("model_id") != model_id:
        raise HTTPException(404, "benchmark model not found")
    features = metadata.get("features")
    if not isinstance(features, list) or not features:
        raise HTTPException(503, "benchmark model feature schema is missing")
    if set(request.features) != set(features):
        raise HTTPException(422, "features must match the registered C-MAPSS feature schema exactly")

    model = _registered_model(metadata)
    prediction = float(model.predict([[request.features[name] for name in features]])[0])
    prediction = min(float(metadata["target_cap_cycles"]), max(0.0, prediction))
    return {
        "model_id": model_id,
        "status": metadata["status"],
        "domain": metadata["domain"],
        "task": metadata["task"],
        "rul_cycles": prediction,
        "machine_telemetry_compatible": False,
    }
