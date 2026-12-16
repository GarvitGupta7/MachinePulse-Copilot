from datetime import datetime
from typing import Any, Literal
from pydantic import BaseModel, ConfigDict, Field

Severity = Literal["low", "medium", "high", "critical"]
IncidentStatus = Literal["open", "acknowledged", "resolved"]


class IncidentCreate(BaseModel):
    machine_id: str = Field(min_length=1, max_length=100)
    title: str = Field(min_length=3, max_length=200)
    description: str = Field(default="", max_length=4000)
    severity: Severity = "medium"
    source: str = Field(default="manual", min_length=1, max_length=32)
    evidence: dict[str, Any] = Field(default_factory=dict)


class IncidentActionCreate(BaseModel):
    action: str = Field(min_length=3, max_length=1000)
    actor: str = Field(default="operator", min_length=1, max_length=100)


class IncidentResolve(BaseModel):
    resolution: str = Field(min_length=3, max_length=2000)
    actor: str = Field(default="operator", min_length=1, max_length=100)


class IncidentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    incident_id: str
    machine_id: str
    title: str
    description: str
    severity: Severity
    status: IncidentStatus
    source: str
    evidence: dict[str, Any]
    actions: list[dict[str, Any]]
    audit_log: list[dict[str, Any]]
    created_at: datetime
    updated_at: datetime
    acknowledged_at: datetime | None
    resolved_at: datetime | None
