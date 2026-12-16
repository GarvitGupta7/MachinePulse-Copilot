from datetime import datetime
from enum import Enum
from typing import Any
import math

from pydantic import BaseModel, Field, model_validator


class DataSource(str, Enum):
    simulation = "simulation"
    replay = "replay"
    hardware = "hardware"


class SensorType(str, Enum):
    vibration = "vibration"
    temperature = "temperature"
    current = "current"
    rpm = "rpm"
    acoustic = "acoustic"


class SensorEvent(BaseModel):
    device_id: str = Field(min_length=1, max_length=100)
    machine_id: str = Field(min_length=1, max_length=100)
    timestamp: datetime
    source: DataSource
    sensor_type: SensorType
    unit: str = Field(min_length=1, max_length=32)
    sampling_rate_hz: float | None = Field(default=None, gt=0)
    values: dict[str, float]
    metadata: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_values(self):
        if not self.values:
            raise ValueError("values must contain at least one measurement")
        if any(not math.isfinite(value) for value in self.values.values()):
            raise ValueError("sensor values must be finite numbers")
        if self.sensor_type == SensorType.vibration:
            # `magnitude` represents a scalar vibration summary. x/y/z represent
            # axis measurements. Neither form implies that a raw waveform exists.
            if "magnitude" not in self.values and not {"x", "y", "z"}.intersection(self.values):
                raise ValueError("vibration events require magnitude or at least one axis: x, y, or z")
            if "magnitude" in self.values and {"x", "y", "z"}.intersection(self.values):
                raise ValueError("use either vibration magnitude or axis values, not both")
        representation = self.metadata.get("signal_representation")
        if representation == "waveform_sample":
            if self.sensor_type != SensorType.vibration:
                raise ValueError("waveform_sample is only valid for vibration events")
            if self.sampling_rate_hz is None:
                raise ValueError("waveform_sample events require sampling_rate_hz")
            if len(self.values) != 1 or next(iter(self.values)) not in {"x", "y", "z"}:
                raise ValueError("waveform_sample events require exactly one signed x, y, or z axis sample")
        if representation == "waveform_window":
            samples = self.metadata.get("samples")
            axis = self.metadata.get("axis")
            if self.sensor_type != SensorType.vibration:
                raise ValueError("waveform_window is only valid for vibration events")
            if self.sampling_rate_hz is None:
                raise ValueError("waveform_window events require sampling_rate_hz")
            if set(self.values) != {"magnitude"}:
                raise ValueError("waveform_window values must include only the window RMS magnitude")
            if axis not in {"x", "y", "z"}:
                raise ValueError("waveform_window metadata requires an x, y, or z axis")
            if not isinstance(samples, list) or not 32 <= len(samples) <= 32768:
                raise ValueError("waveform_window samples must contain between 32 and 32768 points")
            if any(
                isinstance(sample, bool)
                or not isinstance(sample, (int, float))
                or not math.isfinite(sample)
                for sample in samples
            ):
                raise ValueError("waveform_window samples must be finite numbers")
        return self
