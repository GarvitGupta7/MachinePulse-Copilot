from fastapi.testclient import TestClient
from uuid import uuid4
import pytest

from app.main import app


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


def register_simulation_device(client: TestClient) -> tuple[str, str]:
    suffix = uuid4().hex[:8]
    machine_id = f"event_machine_{suffix}"
    device_id = f"event_device_{suffix}"
    assert client.post(
        "/api/v1/machines",
        json={"machine_id": machine_id, "name": "Event Test Motor"},
    ).status_code == 201
    assert client.post(
        "/api/v1/devices",
        json={
            "device_id": device_id,
            "machine_id": machine_id,
            "name": "Event Test Sensor",
            "source": "simulation",
        },
    ).status_code == 201
    return machine_id, device_id


def test_health(client: TestClient):
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_canonical_sensor_event_ingestion(client: TestClient):
    machine_id, device_id = register_simulation_device(client)
    payload = {
        "device_id": device_id,
        "machine_id": machine_id,
        "timestamp": "2026-08-27T10:00:00Z",
        "source": "simulation",
        "sensor_type": "vibration",
        "unit": "g",
        "sampling_rate_hz": 100,
        "values": {"x": 0.12, "y": 0.34, "z": 0.97},
    }
    response = client.post("/api/v1/events", json=payload)
    assert response.status_code == 202
    assert response.json()["accepted"] is True
    assert response.json()["event_id"] > 0
    history = client.get(f"/api/v1/telemetry/{machine_id}")
    assert history.status_code == 200
    assert history.json()[0]["values"] == {"x": 0.12, "y": 0.34, "z": 0.97}


def test_event_ingestion_broadcasts_to_machine_websocket(client: TestClient):
    machine_id, device_id = register_simulation_device(client)
    payload = {
        "device_id": device_id,
        "machine_id": machine_id,
        "timestamp": "2026-08-27T10:00:00Z",
        "source": "simulation",
        "sensor_type": "temperature",
        "unit": "degC",
        "sampling_rate_hz": 1,
        "values": {"value": 44.5},
    }
    with client.websocket_connect(f"/api/v1/ws/telemetry/{machine_id}") as websocket:
        response = client.post("/api/v1/events", json=payload)
        assert response.status_code == 202
        assert websocket.receive_json()["values"] == {"value": 44.5}


def test_canonical_vibration_scalar_summary_is_valid(client: TestClient):
    machine_id, device_id = register_simulation_device(client)
    payload = {
        "device_id": device_id,
        "machine_id": machine_id,
        "timestamp": "2026-08-27T10:00:00Z",
        "source": "simulation",
        "sensor_type": "vibration",
        "unit": "g",
        "sampling_rate_hz": None,
        "values": {"magnitude": 0.42},
        "metadata": {"signal_representation": "scalar_summary"},
    }
    response = client.post("/api/v1/events", json=payload)
    assert response.status_code == 202
    assert response.json()["accepted"] is True


def test_waveform_sample_requires_rate_and_a_single_axis():
    from app.schemas.sensor_event import SensorEvent
    from pydantic import ValidationError

    base = {
        "device_id": "sampled_sensor",
        "machine_id": "sampled_motor",
        "timestamp": "2026-08-27T10:00:00Z",
        "source": "hardware",
        "sensor_type": "vibration",
        "unit": "g",
        "sampling_rate_hz": 32,
        "values": {"x": 0.12},
        "metadata": {"signal_representation": "waveform_sample"},
    }
    assert SensorEvent(**base).values == {"x": 0.12}
    waveform_window = {
        **base,
        "values": {"magnitude": 0.5},
        "metadata": {
            "signal_representation": "waveform_window",
            "axis": "x",
            "samples": [0.1 * (index % 2) for index in range(32)],
        },
    }
    assert len(SensorEvent(**waveform_window).metadata["samples"]) == 32

    for invalid in (
        {**base, "sampling_rate_hz": None},
        {**base, "values": {"x": 0.12, "y": 0.34}},
        {**waveform_window, "metadata": {**waveform_window["metadata"], "samples": [0.1]}},
    ):
        try:
            SensorEvent(**invalid)
            assert False, "invalid waveform_sample payload should fail"
        except ValidationError:
            pass


def test_cmapss_benchmark_model_registry_and_inference(client: TestClient):
    response = client.get("/api/v1/research/models")
    assert response.status_code == 200
    model = next(
        entry
        for entry in response.json()
        if entry["model_id"] == "cmapss_fd001_hist_gradient_boosting_rul"
    )
    assert model["status"] == "benchmark-tested"
    assert model["artifact_available"] is True

    prediction = client.post(
        f"/api/v1/research/models/{model['model_id']}/predict",
        json={"features": {name: 0.1 for name in model["features"]}},
    )
    assert prediction.status_code == 200
    assert 0 <= prediction.json()["rul_cycles"] <= 125
    assert prediction.json()["machine_telemetry_compatible"] is False

    invalid_features = client.post(
        f"/api/v1/research/models/{model['model_id']}/predict",
        json={"features": {"sensor_1": 0.1}},
    )
    assert invalid_features.status_code == 422


def test_research_runs_are_saved_and_filterable(monkeypatch):
    from app.api.v1 import research

    experiment_result = {"model_id": "test-rul-model", "official_test_metrics": {"mae": 1.0, "rmse": 2.0}}
    robustness_result = {"model_id": "test-rul-model", "scenarios": []}
    def fake_experiment(progress_callback):
        progress_callback({
            "percent": 50,
            "stage": "Evaluating official test",
            "checks": [{"name": "Validation", "status": "passed"}],
        })
        return experiment_result

    def fake_robustness(progress_callback):
        progress_callback({
            "percent": 50,
            "stage": "Running scenarios",
            "checks": [{"name": "Noise test", "status": "passed", "mae": 1.0, "rmse": 2.0}],
        })
        return robustness_result

    monkeypatch.setattr(research, "execute_fd001_experiment", fake_experiment)
    monkeypatch.setattr(research, "execute_fd001_robustness", fake_robustness)

    with TestClient(app) as research_client:
        experiment = research_client.post("/api/v1/research/experiments/run")
        robustness = research_client.post("/api/v1/research/robustness/run")

        assert experiment.status_code == 202
        assert experiment.json()["run_type"] == "experiment"
        assert experiment.json()["status"] == "queued"
        assert experiment.json()["result"] is None
        assert robustness.status_code == 202
        assert robustness.json()["run_type"] == "robustness"
        assert robustness.json()["status"] == "queued"

        experiment_history = research_client.get("/api/v1/research/runs?run_type=experiment")
        robustness_history = research_client.get("/api/v1/research/runs?run_type=robustness")
        assert experiment_history.status_code == 200
        finished_experiment = next(
            run for run in experiment_history.json()
            if run["run_id"] == experiment.json()["run_id"]
        )
        assert finished_experiment["status"] == "completed"
        assert finished_experiment["result"] == experiment_result
        assert finished_experiment["progress"]["checks"][0]["status"] == "passed"
        finished_robustness = next(
            run for run in robustness_history.json()
            if run["run_id"] == robustness.json()["run_id"]
        )
        assert finished_robustness["status"] == "completed"
        assert finished_robustness["result"] == robustness_result
        assert finished_robustness["progress"]["checks"][0]["mae"] == 1.0
        assert all(run["run_type"] == "robustness" for run in robustness_history.json())


def test_canonical_vibration_rejects_empty_or_mixed_representation():
    from app.schemas.sensor_event import SensorEvent
    from pydantic import ValidationError
    base = {
        "device_id": "sim_motor_invalid",
        "machine_id": "machine_invalid",
        "timestamp": "2026-08-27T10:00:00Z",
        "source": "simulation",
        "sensor_type": "vibration",
        "unit": "g",
        "values": {"temperature": 42.0},
    }
    try:
        SensorEvent(**base)
        assert False, "vibration event without magnitude or axis should fail"
    except ValidationError:
        pass
    try:
        SensorEvent(**{**base, "values": {"magnitude": 0.2, "x": 0.1}})
        assert False, "mixed scalar and axis representation should fail"
    except ValidationError:
        pass
