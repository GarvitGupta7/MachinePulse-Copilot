from datetime import datetime
from pydantic import BaseModel, ConfigDict

class TelemetryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    device_id: str
    machine_id: str
    timestamp: datetime
    source: str
    sensor_type: str
    unit: str
    sampling_rate_hz: float | None
    values: dict[str, float]
    event_metadata: dict
