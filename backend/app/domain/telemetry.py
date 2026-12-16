from datetime import datetime
from sqlalchemy import DateTime, Float, JSON, String
from sqlalchemy.orm import Mapped, mapped_column
from app.db.base import Base

class TelemetryEvent(Base):
    __tablename__ = "telemetry_events"
    id: Mapped[int] = mapped_column(primary_key=True)
    device_id: Mapped[str] = mapped_column(String(100), index=True)
    machine_id: Mapped[str] = mapped_column(String(100), index=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime, index=True)
    source: Mapped[str] = mapped_column(String(32), index=True)
    sensor_type: Mapped[str] = mapped_column(String(32), index=True)
    unit: Mapped[str] = mapped_column(String(32))
    sampling_rate_hz: Mapped[float | None] = mapped_column(Float, nullable=True)
    values: Mapped[dict] = mapped_column(JSON)
    event_metadata: Mapped[dict] = mapped_column(JSON, default=dict)
