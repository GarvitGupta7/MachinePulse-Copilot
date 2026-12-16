from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.db.deps import get_db
from app.domain.machine import Machine
from app.schemas.machine import MachineCreate, MachineRead, MachineUpdate

router = APIRouter(prefix="/machines", tags=["machines"])

@router.post("", response_model=MachineRead, status_code=status.HTTP_201_CREATED)
def create_machine(payload: MachineCreate, db: Session = Depends(get_db)):
    if db.scalar(select(Machine).where(Machine.machine_id == payload.machine_id)):
        raise HTTPException(409, "machine_id already exists")
    obj = Machine(**payload.model_dump())
    db.add(obj); db.commit(); db.refresh(obj)
    return obj

@router.get("", response_model=list[MachineRead])
def list_machines(active_only: bool = Query(False), db: Session = Depends(get_db)):
    stmt = select(Machine).order_by(Machine.created_at.desc())
    if active_only: stmt = stmt.where(Machine.is_active.is_(True))
    return list(db.scalars(stmt))

@router.get("/{machine_id}", response_model=MachineRead)
def get_machine(machine_id: str, db: Session = Depends(get_db)):
    obj = db.scalar(select(Machine).where(Machine.machine_id == machine_id))
    if not obj: raise HTTPException(404, "machine not found")
    return obj

@router.patch("/{machine_id}", response_model=MachineRead)
def update_machine(machine_id: str, payload: MachineUpdate, db: Session = Depends(get_db)):
    obj = db.scalar(select(Machine).where(Machine.machine_id == machine_id))
    if not obj: raise HTTPException(404, "machine not found")
    for key, value in payload.model_dump(exclude_unset=True).items(): setattr(obj, key, value)
    db.commit(); db.refresh(obj); return obj

@router.delete("/{machine_id}", status_code=status.HTTP_204_NO_CONTENT)
def deactivate_machine(machine_id: str, db: Session = Depends(get_db)):
    obj = db.scalar(select(Machine).where(Machine.machine_id == machine_id))
    if not obj: raise HTTPException(404, "machine not found")
    obj.is_active = False; db.commit()
