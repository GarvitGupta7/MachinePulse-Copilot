from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field
from app.schemas.sensor_event import DataSource

class DeviceCreate(BaseModel):
    device_id: str = Field(min_length=1, max_length=100)
    machine_id: str = Field(min_length=1, max_length=100)
    name: str = Field(min_length=1, max_length=200)
    source: DataSource = DataSource.simulation

class DeviceUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    status: str | None = Field(default=None, max_length=32)
    is_active: bool | None = None

class DeviceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    device_id: str
    machine_id: str
    name: str
    source: str
    status: str
    is_active: bool
    created_at: datetime
