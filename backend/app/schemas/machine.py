from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field

class MachineCreate(BaseModel):
    machine_id: str = Field(min_length=1, max_length=100)
    name: str = Field(min_length=1, max_length=200)
    machine_type: str = Field(default="generic", max_length=100)

class MachineUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    machine_type: str | None = Field(default=None, max_length=100)
    is_active: bool | None = None

class MachineRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    machine_id: str
    name: str
    machine_type: str
    is_active: bool
    created_at: datetime
