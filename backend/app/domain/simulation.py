from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Float, JSON, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class SimulationSessionRecord(Base):
    __tablename__ = "simulation_sessions"

    session_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    machine_id: Mapped[str] = mapped_column(String(100), index=True)
    device_id: Mapped[str] = mapped_column(String(100))
    interval_seconds: Mapped[float] = mapped_column(Float)
    status: Mapped[str] = mapped_column(String(16), index=True)
    elapsed_seconds: Mapped[float] = mapped_column(Float, default=0.0)
    profile: Mapped[dict] = mapped_column(JSON)
    operating: Mapped[dict] = mapped_column(JSON)
    health: Mapped[dict] = mapped_column(JSON)
    perturbations: Mapped[dict] = mapped_column(JSON)
    validation_status: Mapped[str] = mapped_column(String(32), default="simulation-tested")
    model_evidence: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )
