from typing import Literal
from pydantic import BaseModel, Field

class MachineProfileInput(BaseModel):
    rated_rpm: float = Field(1500.0, gt=0, le=100000)
    rated_current_a: float = Field(2.2, gt=0, le=10000)
    nominal_temperature_c: float = Field(42.0, ge=-50, le=300)
    ambient_temperature_c: float = Field(25.0, ge=-50, le=100)
    nominal_vibration_g: float = Field(0.08, ge=0, le=100)

class OperatingStateInput(BaseModel):
    load_pct: float = Field(45.0, ge=0, le=150)
    speed_pct: float = Field(100.0, ge=20, le=120)
    cooling_efficiency_pct: float = Field(100.0, ge=10, le=100)

class HealthStateInput(BaseModel):
    imbalance_severity_pct: float = Field(0.0, ge=0, le=100)
    degradation_pct: float = Field(0.0, ge=0, le=100)
    thermal_stress_pct: float = Field(0.0, ge=0, le=100)

class SensorPerturbationsInput(BaseModel):
    noise_pct: float = Field(0.0, ge=0, le=100)
    drift_pct: float = Field(0.0, ge=0, le=100)
    missing_sample_pct: float = Field(0.0, ge=0, le=100)
    dropout_sensor: Literal["temperature", "rpm", "current", "vibration"] | None = None

class SimulationStart(BaseModel):
    machine_id: str
    device_id: str
    interval_seconds: float = Field(default=0.5, ge=0.1, le=60)
    profile: MachineProfileInput = Field(default_factory=MachineProfileInput)
    operating: OperatingStateInput = Field(default_factory=OperatingStateInput)
    health: HealthStateInput = Field(default_factory=HealthStateInput)
    perturbations: SensorPerturbationsInput = Field(default_factory=SensorPerturbationsInput)

class SimulationUpdate(BaseModel):
    operating: OperatingStateInput | None = None
    health: HealthStateInput | None = None
    perturbations: SensorPerturbationsInput | None = None
