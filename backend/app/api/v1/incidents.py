from datetime import datetime, timezone
from uuid import uuid4
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.db.deps import get_db
from app.domain.incident import Incident
from app.domain.machine import Machine
from app.schemas.incident import IncidentActionCreate, IncidentCreate, IncidentRead, IncidentResolve

router = APIRouter(prefix="/incidents", tags=["incidents"])


def utc_now() -> datetime:
    # Match the project's SQLite DateTime storage convention (UTC, naive).
    return datetime.now(timezone.utc).replace(tzinfo=None)


def append_audit(incident: Incident, event: str, actor: str, detail: str = "") -> None:
    incident.audit_log = [*incident.audit_log, {"event": event, "actor": actor, "detail": detail, "timestamp": utc_now().isoformat() + "Z"}]
    incident.updated_at = utc_now()


@router.post("", response_model=IncidentRead, status_code=status.HTTP_201_CREATED)
def create_incident(payload: IncidentCreate, db: Session = Depends(get_db)):
    machine = db.scalar(select(Machine).where(Machine.machine_id == payload.machine_id, Machine.is_active.is_(True)))
    if not machine:
        raise HTTPException(404, "active machine not found")
    now = utc_now()
    incident = Incident(
        incident_id=str(uuid4()), machine_id=payload.machine_id, title=payload.title,
        description=payload.description, severity=payload.severity, status="open",
        source=payload.source, evidence=payload.evidence, actions=[],
        audit_log=[{"event": "created", "actor": "operator", "detail": "Incident created", "timestamp": now.isoformat() + "Z"}],
        created_at=now, updated_at=now,
    )
    db.add(incident); db.commit(); db.refresh(incident)
    return incident


@router.get("", response_model=list[IncidentRead])
def list_incidents(machine_id: str | None = Query(None), incident_status: str | None = Query(None, alias="status"), db: Session = Depends(get_db)):
    stmt = select(Incident).order_by(Incident.created_at.desc())
    if machine_id:
        stmt = stmt.where(Incident.machine_id == machine_id)
    if incident_status:
        if incident_status not in {"open", "acknowledged", "resolved"}:
            raise HTTPException(422, "status must be open, acknowledged, or resolved")
        stmt = stmt.where(Incident.status == incident_status)
    return list(db.scalars(stmt))


@router.get("/{incident_id}", response_model=IncidentRead)
def get_incident(incident_id: str, db: Session = Depends(get_db)):
    incident = db.scalar(select(Incident).where(Incident.incident_id == incident_id))
    if not incident:
        raise HTTPException(404, "incident not found")
    return incident


@router.post("/{incident_id}/acknowledge", response_model=IncidentRead)
def acknowledge_incident(incident_id: str, db: Session = Depends(get_db)):
    incident = db.scalar(select(Incident).where(Incident.incident_id == incident_id))
    if not incident:
        raise HTTPException(404, "incident not found")
    if incident.status == "resolved":
        raise HTTPException(409, "resolved incidents cannot be acknowledged")
    if incident.status == "open":
        incident.status = "acknowledged"
        incident.acknowledged_at = utc_now()
        append_audit(incident, "acknowledged", "operator", "Incident acknowledged")
        db.commit(); db.refresh(incident)
    return incident


@router.post("/{incident_id}/actions", response_model=IncidentRead, status_code=status.HTTP_200_OK)
def add_maintenance_action(incident_id: str, payload: IncidentActionCreate, db: Session = Depends(get_db)):
    incident = db.scalar(select(Incident).where(Incident.incident_id == incident_id))
    if not incident:
        raise HTTPException(404, "incident not found")
    if incident.status == "resolved":
        raise HTTPException(409, "cannot add actions to a resolved incident")
    now = utc_now()
    action = {"action": payload.action, "actor": payload.actor, "timestamp": now.isoformat() + "Z"}
    incident.actions = [*incident.actions, action]
    append_audit(incident, "maintenance_action_recorded", payload.actor, payload.action)
    db.commit(); db.refresh(incident)
    return incident


@router.post("/{incident_id}/resolve", response_model=IncidentRead)
def resolve_incident(incident_id: str, payload: IncidentResolve, db: Session = Depends(get_db)):
    incident = db.scalar(select(Incident).where(Incident.incident_id == incident_id))
    if not incident:
        raise HTTPException(404, "incident not found")
    if incident.status == "resolved":
        return incident
    now = utc_now()
    incident.status = "resolved"
    incident.resolved_at = now
    incident.actions = [*incident.actions, {"action": "Resolution: " + payload.resolution, "actor": payload.actor, "timestamp": now.isoformat() + "Z"}]
    append_audit(incident, "resolved", payload.actor, payload.resolution)
    db.commit(); db.refresh(incident)
    return incident
