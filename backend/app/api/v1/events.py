from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.db.deps import get_db
from app.schemas.sensor_event import SensorEvent
from app.services.telemetry import store_event
from app.streaming.manager import manager

router = APIRouter(prefix="/events", tags=["telemetry"])


@router.post("", status_code=status.HTTP_202_ACCEPTED)
async def ingest_event(event: SensorEvent, db: Session = Depends(get_db)) -> dict:
    stored = store_event(db, event)
    payload = event.model_dump(mode="json")
    await manager.broadcast(event.machine_id, payload)
    return {"accepted": True, "event_id": stored.id, "event": payload}
