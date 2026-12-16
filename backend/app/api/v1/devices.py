from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.db.deps import get_db
from app.domain.device import Device
from app.domain.machine import Machine
from app.schemas.device import DeviceCreate, DeviceRead, DeviceUpdate

router = APIRouter(prefix="/devices", tags=["devices"])

@router.post("", response_model=DeviceRead, status_code=status.HTTP_201_CREATED)
def create_device(payload: DeviceCreate, db: Session = Depends(get_db)):
    if not db.scalar(select(Machine).where(Machine.machine_id == payload.machine_id, Machine.is_active.is_(True))):
        raise HTTPException(404, "active machine not found")
    if db.scalar(select(Device).where(Device.device_id == payload.device_id)):
        raise HTTPException(409, "device_id already exists")
    data = payload.model_dump(); data["source"] = payload.source.value
    obj = Device(**data); db.add(obj); db.commit(); db.refresh(obj); return obj

@router.get("", response_model=list[DeviceRead])
def list_devices(machine_id: str | None = Query(None), db: Session = Depends(get_db)):
    stmt = select(Device).order_by(Device.created_at.desc())
    if machine_id: stmt = stmt.where(Device.machine_id == machine_id)
    return list(db.scalars(stmt))

@router.patch("/{device_id}", response_model=DeviceRead)
def update_device(device_id: str, payload: DeviceUpdate, db: Session = Depends(get_db)):
    obj = db.scalar(select(Device).where(Device.device_id == device_id))
    if not obj: raise HTTPException(404, "device not found")
    for key, value in payload.model_dump(exclude_unset=True).items(): setattr(obj, key, value)
    db.commit(); db.refresh(obj); return obj

@router.delete("/{device_id}", status_code=status.HTTP_204_NO_CONTENT)
def deactivate_device(device_id: str, db: Session = Depends(get_db)):
    obj = db.scalar(select(Device).where(Device.device_id == device_id))
    if not obj:
        raise HTTPException(404, "device not found")
    obj.is_active = False
    db.commit()
