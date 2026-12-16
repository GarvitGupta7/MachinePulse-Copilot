from sqlalchemy import select
from sqlalchemy.orm import Session
from fastapi import HTTPException

from app.domain.device import Device
from app.domain.machine import Machine
from app.domain.telemetry import TelemetryEvent
from app.schemas.sensor_event import SensorEvent


def store_event(db: Session, payload: SensorEvent) -> TelemetryEvent:
    machine = db.scalar(
        select(Machine).where(
            Machine.machine_id == payload.machine_id,
            Machine.is_active.is_(True),
        )
    )
    if not machine:
        raise HTTPException(404, "active machine not found")

    device = db.scalar(
        select(Device).where(
            Device.device_id == payload.device_id,
            Device.machine_id == payload.machine_id,
            Device.is_active.is_(True),
        )
    )
    if not device:
        raise HTTPException(404, "active device not found for machine")
    if device.source != payload.source.value:
        raise HTTPException(422, "event source does not match registered device source")

    event = TelemetryEvent(
        device_id=payload.device_id,
        machine_id=payload.machine_id,
        timestamp=payload.timestamp,
        source=payload.source.value,
        sensor_type=payload.sensor_type.value,
        unit=payload.unit,
        sampling_rate_hz=payload.sampling_rate_hz,
        values=payload.values,
        event_metadata=payload.metadata,
    )
    db.add(event)
    db.commit()
    db.refresh(event)
    return event
