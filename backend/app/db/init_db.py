from sqlalchemy import inspect, text

from app.db.base import Base
from app.db.session import engine
from app.domain.machine import Machine
from app.domain.device import Device
from app.domain.telemetry import TelemetryEvent
from app.domain.incident import Incident
from app.domain.simulation import SimulationSessionRecord
from app.domain.research import ResearchRun

def init_db() -> None:
    Base.metadata.create_all(bind=engine)
    columns = {column["name"] for column in inspect(engine).get_columns("research_runs")}
    migrations = {
        "status": "VARCHAR(16) NOT NULL DEFAULT 'completed'",
        "progress": "JSON",
        "error": "TEXT",
    }
    with engine.begin() as connection:
        for name, definition in migrations.items():
            if name not in columns:
                connection.execute(text(f"ALTER TABLE research_runs ADD COLUMN {name} {definition}"))
        connection.execute(text(
            "UPDATE research_runs SET status = 'failed', "
            "error = 'Application restarted before this run finished' "
            "WHERE status IN ('queued', 'running')"
        ))
