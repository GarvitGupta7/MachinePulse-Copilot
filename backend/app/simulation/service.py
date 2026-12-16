from __future__ import annotations
import asyncio
from datetime import datetime, timezone
from uuid import uuid4
from app.db.session import SessionLocal
from app.domain.simulation import SimulationSessionRecord
from app.domain.telemetry import TelemetryEvent
from app.simulation.engine import MachineProfile, OperatingState, HealthState, SensorPerturbations, generate_frame
from app.streaming.manager import manager

class SimulationService:
    def __init__(self):
        self.tasks: dict[str, asyncio.Task] = {}
        self.sessions: dict[str, dict] = {}

    def _persist(self, state: dict) -> None:
        with SessionLocal() as db:
            record = db.get(SimulationSessionRecord, state["session_id"])
            if record is None:
                record = SimulationSessionRecord(session_id=state["session_id"])
                db.add(record)
            record.machine_id = state["machine_id"]
            record.device_id = state["device_id"]
            record.interval_seconds = state["interval_seconds"]
            record.status = state["status"]
            record.elapsed_seconds = state["elapsed_seconds"]
            record.profile = dict(state["profile"])
            record.operating = dict(state["operating"])
            record.health = dict(state["health"])
            record.perturbations = dict(state["perturbations"])
            record.validation_status = state["validation_status"]
            record.model_evidence = state["model_evidence"]
            record.updated_at = datetime.now(timezone.utc)
            db.commit()

    async def restore(self) -> None:
        tasks = list(self.tasks.values())
        for task in tasks:
            task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
        self.tasks.clear()
        self.sessions.clear()

        with SessionLocal() as db:
            records = list(db.query(SimulationSessionRecord).order_by(SimulationSessionRecord.created_at))
            for record in records:
                if record.status == "running":
                    record.status = "paused"
                    record.updated_at = datetime.now(timezone.utc)
                self.sessions[record.session_id] = {
                    "session_id": record.session_id,
                    "machine_id": record.machine_id,
                    "device_id": record.device_id,
                    "interval_seconds": record.interval_seconds,
                    "status": record.status,
                    "elapsed_seconds": record.elapsed_seconds,
                    "profile": dict(record.profile),
                    "operating": dict(record.operating),
                    "health": dict(record.health),
                    "perturbations": dict(record.perturbations),
                    "validation_status": record.validation_status,
                    "model_evidence": record.model_evidence,
                }
            db.commit()

    async def pause_all(self) -> None:
        tasks = []
        for session_id, state in self.sessions.items():
            if state["status"] in {"running", "paused"}:
                state["status"] = "paused"
                self._persist(state)
                task = self.tasks.pop(session_id, None)
                if task:
                    task.cancel()
                    tasks.append(task)
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)

    async def start(self, machine_id: str, device_id: str, interval_seconds: float, profile: dict, operating: dict, health: dict, perturbations: dict) -> dict:
        tasks = []
        for existing_id, existing in list(self.sessions.items()):
            if existing["machine_id"] == machine_id and existing["status"] in {"running", "paused"}:
                existing["status"] = "stopped"
                task = self.tasks.pop(existing_id, None)
                self._persist(existing)
                if task:
                    task.cancel()
                    tasks.append(task)
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
        session_id = str(uuid4())
        state = {
            "session_id": session_id, "machine_id": machine_id, "device_id": device_id,
            "interval_seconds": interval_seconds, "status": "running", "elapsed_seconds": 0.0,
            "profile": profile, "operating": operating, "health": health, "perturbations": perturbations,
            "validation_status": "simulation-tested", "model_evidence": False,
        }
        self.sessions[session_id] = state
        self._persist(state)
        self.tasks[session_id] = asyncio.create_task(self._run(state))
        return state

    def update(self, session_id: str, operating: dict | None, health: dict | None, perturbations: dict | None) -> dict | None:
        state = self.sessions.get(session_id)
        if not state or state["status"] not in {"running", "paused"}:
            return None
        if operating is not None:
            state["operating"] = operating
        if health is not None:
            state["health"] = health
        if perturbations is not None:
            state["perturbations"] = perturbations
        self._persist(state)
        return state

    async def pause(self, session_id: str) -> dict | None:
        state = self.sessions.get(session_id)
        if not state or state["status"] != "running":
            return None
        state["status"] = "paused"
        task = self.tasks.pop(session_id, None)
        if task:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
        self._persist(state)
        return state

    async def resume(self, session_id: str) -> dict | None:
        state = self.sessions.get(session_id)
        if not state or state["status"] != "paused":
            return None
        state["status"] = "running"
        self._persist(state)
        self.tasks[session_id] = asyncio.create_task(self._run(state))
        return state

    async def stop(self, session_id: str) -> dict | None:
        state = self.sessions.get(session_id)
        if not state: return None
        state["status"] = "stopped"
        self._persist(state)
        task = self.tasks.pop(session_id, None)
        if task:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
        return state

    async def _run(self, state: dict):
        try:
            while state["status"] == "running":
                frame = generate_frame(
                    state["elapsed_seconds"], MachineProfile(**state["profile"]),
                    OperatingState(**state["operating"]), HealthState(**state["health"]),
                    SensorPerturbations(**state["perturbations"]),
                )
                timestamp = datetime.now(timezone.utc)
                measurements = [("temperature", "degC", frame.temperature_c), ("rpm", "rpm", frame.rpm), ("current", "A", frame.current_a), ("vibration", "g", frame.vibration_g)]
                for sensor_type, unit, value in measurements:
                    if value is None: continue
                    values = {"magnitude": value} if sensor_type == "vibration" else {"value": value}
                    # The simulator emits one scalar vibration summary per tick,
                    # not a high-rate sampled waveform. Do not claim a waveform rate.
                    sampling_rate_hz = None if sensor_type == "vibration" else 1.0
                    metadata = {
                        "simulation_session_id": state["session_id"],
                        "simulation_environment": "virtual_machine_v1",
                        "validation_status": "simulation-tested",
                        "signal_representation": "scalar_summary" if sensor_type == "vibration" else "scalar_measurement",
                    }
                    payload = {"device_id": state["device_id"], "machine_id": state["machine_id"], "timestamp": timestamp.isoformat(), "source": "simulation", "sensor_type": sensor_type, "unit": unit, "sampling_rate_hz": sampling_rate_hz, "values": values, "metadata": metadata}
                    with SessionLocal() as db:
                        db.add(TelemetryEvent(device_id=state["device_id"], machine_id=state["machine_id"], timestamp=timestamp, source="simulation", sensor_type=sensor_type, unit=unit, sampling_rate_hz=sampling_rate_hz, values=values, event_metadata=metadata)); db.commit()
                    await manager.broadcast(state["machine_id"], payload)
                state["elapsed_seconds"] = round(state["elapsed_seconds"] + state["interval_seconds"], 3)
                self._persist(state)
                await asyncio.sleep(state["interval_seconds"])
        except asyncio.CancelledError:
            pass

simulation_service = SimulationService()
