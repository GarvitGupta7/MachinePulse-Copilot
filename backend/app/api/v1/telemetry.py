from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.db.deps import get_db
from app.domain.telemetry import TelemetryEvent
from app.schemas.sensor_event import SensorEvent
from app.schemas.telemetry import TelemetryRead
from app.services.telemetry import store_event
from app.streaming.manager import manager

router = APIRouter(prefix="/telemetry", tags=["telemetry"])

@router.post("", response_model=TelemetryRead, status_code=status.HTTP_202_ACCEPTED)
async def ingest(payload: SensorEvent, db: Session = Depends(get_db)):
    event = store_event(db, payload)
    await manager.broadcast(payload.machine_id, payload.model_dump(mode="json"))
    return event

@router.get("/{machine_id}", response_model=list[TelemetryRead])
def history(machine_id: str, sensor_type: str | None = Query(None), limit: int = Query(100, ge=1, le=5000), db: Session = Depends(get_db)):
    stmt = select(TelemetryEvent).where(TelemetryEvent.machine_id == machine_id)
    if sensor_type: stmt = stmt.where(TelemetryEvent.sensor_type == sensor_type)
    stmt = stmt.order_by(TelemetryEvent.timestamp.desc()).limit(limit)
    return list(db.scalars(stmt))
