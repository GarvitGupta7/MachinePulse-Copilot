from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.db.deps import get_db
from app.domain.device import Device
from app.domain.machine import Machine
from app.schemas.simulation import SimulationStart, SimulationUpdate
from app.simulation.service import simulation_service

router = APIRouter(prefix="/simulation", tags=["simulation"])

@router.get("/capabilities")
def capabilities():
    return {
        "environment": "virtual_machine_v1",
        "controls": ["load_pct", "speed_pct", "cooling_efficiency_pct", "imbalance_severity_pct", "degradation_pct", "thermal_stress_pct"],
        "perturbations": ["noise_pct", "drift_pct", "missing_sample_pct", "dropout_sensor"],
        "validation_status": "simulation-tested",
        "digital_twin_claim": False,
    }

@router.post("/sessions", status_code=201)
async def start(payload: SimulationStart, db: Session = Depends(get_db)):
    if not db.scalar(select(Machine).where(Machine.machine_id == payload.machine_id, Machine.is_active.is_(True))): raise HTTPException(404, "active machine not found")
    device = db.scalar(select(Device).where(Device.device_id == payload.device_id, Device.machine_id == payload.machine_id, Device.source == "simulation", Device.is_active.is_(True)))
    if not device: raise HTTPException(404, "active simulation device not found")
    return await simulation_service.start(payload.machine_id, payload.device_id, payload.interval_seconds, payload.profile.model_dump(), payload.operating.model_dump(), payload.health.model_dump(), payload.perturbations.model_dump())

@router.get("/sessions")
def sessions(): return list(simulation_service.sessions.values())

@router.patch("/sessions/{session_id}")
def update(session_id: str, payload: SimulationUpdate):
    state = simulation_service.update(session_id, payload.operating.model_dump() if payload.operating else None, payload.health.model_dump() if payload.health else None, payload.perturbations.model_dump() if payload.perturbations else None)
    if not state: raise HTTPException(404, "running simulation session not found")
    return state

@router.post("/sessions/{session_id}/pause")
async def pause(session_id: str):
    state = await simulation_service.pause(session_id)
    if not state:
        raise HTTPException(404, "running simulation session not found")
    return state

@router.post("/sessions/{session_id}/resume")
async def resume(session_id: str):
    state = await simulation_service.resume(session_id)
    if not state:
        raise HTTPException(404, "paused simulation session not found")
    return state

@router.delete("/sessions/{session_id}")
async def stop(session_id: str):
    state = await simulation_service.stop(session_id)
    if not state: raise HTTPException(404, "simulation session not found")
    return state
