import time
from uuid import uuid4
from fastapi.testclient import TestClient
from app.main import app


def ids():
    suffix = uuid4().hex[:8]
    return f"machine_{suffix}", f"device_{suffix}"


def test_machine_device_telemetry_flow():
    machine_id, device_id = ids()
    with TestClient(app) as client:
        r = client.post("/api/v1/machines", json={"machine_id": machine_id, "name": "Test Motor", "machine_type": "motor"})
        assert r.status_code == 201
        r = client.post("/api/v1/devices", json={"device_id": device_id, "machine_id": machine_id, "name": "Virtual Sensor Hub", "source": "simulation"})
        assert r.status_code == 201
        payload = {"device_id": device_id, "machine_id": machine_id, "timestamp": "2026-08-27T10:00:00Z", "source": "simulation", "sensor_type": "temperature", "unit": "degC", "sampling_rate_hz": 1, "values": {"value": 57.2}}
        r = client.post("/api/v1/telemetry", json=payload)
        assert r.status_code == 202
        r = client.get(f"/api/v1/telemetry/{machine_id}")
        assert r.status_code == 200
        assert r.json()[0]["values"]["value"] == 57.2


def test_virtual_machine_capabilities_exposed():
    with TestClient(app) as client:
        r = client.get("/api/v1/simulation/capabilities")
        assert r.status_code == 200
        body = r.json()
        assert body["environment"] == "virtual_machine_v1"
        assert body["digital_twin_claim"] is False
        assert "load_pct" in body["controls"]
        assert "noise_pct" in body["perturbations"]


def test_simulation_session_persists_events():
    machine_id, device_id = ids()
    with TestClient(app) as client:
        client.post("/api/v1/machines", json={"machine_id": machine_id, "name": "Sim Motor"})
        client.post("/api/v1/devices", json={"device_id": device_id, "machine_id": machine_id, "name": "Simulator", "source": "simulation"})
        r = client.post("/api/v1/simulation/sessions", json={"machine_id": machine_id, "device_id": device_id, "interval_seconds": 0.1})
        assert r.status_code == 201
        session_id = r.json()["session_id"]
        import time; time.sleep(0.25)
        r = client.delete(f"/api/v1/simulation/sessions/{session_id}")
        assert r.status_code == 200
        r = client.get(f"/api/v1/telemetry/{machine_id}")
        assert len(r.json()) >= 4
        vibration = client.get(f"/api/v1/telemetry/{machine_id}?sensor_type=vibration")
        assert vibration.status_code == 200
        assert vibration.json(), "simulator should have emitted a vibration summary"
        event = vibration.json()[0]
        assert "magnitude" in event["values"]
        assert event["sampling_rate_hz"] is None
        assert event["event_metadata"]["signal_representation"] == "scalar_summary"


def test_simulation_pause_resume_and_device_deactivation():
    machine_id, device_id = ids()
    with TestClient(app) as client:
        assert client.post("/api/v1/machines", json={"machine_id": machine_id, "name": "Control Test Motor"}).status_code == 201
        assert client.post("/api/v1/devices", json={"device_id": device_id, "machine_id": machine_id, "name": "Control Device", "source": "simulation"}).status_code == 201
        started = client.post("/api/v1/simulation/sessions", json={"machine_id": machine_id, "device_id": device_id, "interval_seconds": 0.5})
        assert started.status_code == 201
        session_id = started.json()["session_id"]
        paused = client.post(f"/api/v1/simulation/sessions/{session_id}/pause")
        assert paused.status_code == 200
        assert paused.json()["status"] == "paused"
        updated = client.patch(f"/api/v1/simulation/sessions/{session_id}", json={"operating": {"load_pct": 70, "speed_pct": 100, "cooling_efficiency_pct": 100}})
        assert updated.status_code == 200
        assert updated.json()["operating"]["load_pct"] == 70
        resumed = client.post(f"/api/v1/simulation/sessions/{session_id}/resume")
        assert resumed.status_code == 200
        assert resumed.json()["status"] == "running"
        assert client.delete(f"/api/v1/simulation/sessions/{session_id}").status_code == 200
        assert client.delete(f"/api/v1/devices/{device_id}").status_code == 204
        devices = client.get(f"/api/v1/devices?machine_id={machine_id}")
        assert devices.status_code == 200
        assert devices.json()[0]["is_active"] is False


def test_simulation_session_survives_backend_restart():
    machine_id, device_id = ids()
    session_id = None
    with TestClient(app) as client:
        assert client.post("/api/v1/machines", json={"machine_id": machine_id, "name": "Restart Test Motor"}).status_code == 201
        assert client.post("/api/v1/devices", json={"device_id": device_id, "machine_id": machine_id, "name": "Restart Test Sensor", "source": "simulation"}).status_code == 201
        started = client.post("/api/v1/simulation/sessions", json={"machine_id": machine_id, "device_id": device_id, "interval_seconds": 0.1})
        assert started.status_code == 201
        session_id = started.json()["session_id"]
        updated = client.patch(
            f"/api/v1/simulation/sessions/{session_id}",
            json={"operating": {"load_pct": 67}},
        )
        assert updated.status_code == 200
        time.sleep(0.15)

    with TestClient(app) as client:
        restored = next(
            session
            for session in client.get("/api/v1/simulation/sessions").json()
            if session["session_id"] == session_id
        )
        assert restored["status"] == "paused"
        assert restored["operating"]["load_pct"] == 67
        assert restored["elapsed_seconds"] > 0
        resumed = client.post(f"/api/v1/simulation/sessions/{session_id}/resume")
        assert resumed.status_code == 200
        assert resumed.json()["status"] == "running"
        stopped = client.delete(f"/api/v1/simulation/sessions/{session_id}")
        assert stopped.status_code == 200
        assert stopped.json()["status"] == "stopped"


def test_incident_lifecycle_is_persisted_and_audited():
    machine_id, _ = ids()
    with TestClient(app) as client:
        created_machine = client.post("/api/v1/machines", json={"machine_id": machine_id, "name": "Incident Test Motor"})
        assert created_machine.status_code == 201
        created = client.post("/api/v1/incidents", json={
            "machine_id": machine_id,
            "title": "Elevated vibration requires inspection",
            "description": "Operator observed an increase in vibration magnitude.",
            "severity": "high",
            "source": "manual",
            "evidence": {"source": "simulation", "vibration_magnitude_g": 0.41},
        })
        assert created.status_code == 201
        incident_id = created.json()["incident_id"]
        assert created.json()["status"] == "open"
        ack = client.post(f"/api/v1/incidents/{incident_id}/acknowledge")
        assert ack.status_code == 200
        assert ack.json()["status"] == "acknowledged"
        action = client.post(f"/api/v1/incidents/{incident_id}/actions", json={"action": "Inspect the coupling and mounting bolts"})
        assert action.status_code == 200
        assert len(action.json()["actions"]) == 1
        resolved = client.post(f"/api/v1/incidents/{incident_id}/resolve", json={"resolution": "Mounting bolts checked and tightened; vibration returned to baseline."})
        assert resolved.status_code == 200
        assert resolved.json()["status"] == "resolved"
        assert len(resolved.json()["audit_log"]) >= 4
        assert client.get(f"/api/v1/incidents/{incident_id}").json()["status"] == "resolved"
        assert client.post(f"/api/v1/incidents/{incident_id}/actions", json={"action": "Should be rejected"}).status_code == 409
