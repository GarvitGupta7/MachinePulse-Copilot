from __future__ import annotations
from dataclasses import dataclass
import math
import random

@dataclass(frozen=True)
class MachineProfile:
    rated_rpm: float = 1500.0
    rated_current_a: float = 2.2
    nominal_temperature_c: float = 42.0
    ambient_temperature_c: float = 25.0
    nominal_vibration_g: float = 0.08

@dataclass(frozen=True)
class OperatingState:
    load_pct: float = 45.0
    speed_pct: float = 100.0
    cooling_efficiency_pct: float = 100.0

@dataclass(frozen=True)
class HealthState:
    imbalance_severity_pct: float = 0.0
    degradation_pct: float = 0.0
    thermal_stress_pct: float = 0.0

@dataclass(frozen=True)
class SensorPerturbations:
    noise_pct: float = 0.0
    drift_pct: float = 0.0
    missing_sample_pct: float = 0.0
    dropout_sensor: str | None = None

@dataclass(frozen=True)
class SimulationFrame:
    temperature_c: float | None
    rpm: float | None
    current_a: float | None
    vibration_g: float | None


def _clamp(value: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, value))


def generate_frame(
    t: float,
    profile: MachineProfile,
    operating: OperatingState,
    health: HealthState,
    perturbations: SensorPerturbations,
    rng: random.Random | None = None,
) -> SimulationFrame:
    """Generate coherent virtual-machine telemetry.

    Ground-truth controls shape the physical proxy relationships but are never
    intended as model inputs. This is a software simulation environment, not a
    validated digital twin.
    """
    rng = rng or random.Random()
    load = _clamp(operating.load_pct / 100.0, 0.0, 1.5)
    speed = _clamp(operating.speed_pct / 100.0, 0.2, 1.2)
    cooling = _clamp(operating.cooling_efficiency_pct / 100.0, 0.1, 1.0)
    imbalance = _clamp(health.imbalance_severity_pct / 100.0, 0.0, 1.0)
    degradation = _clamp(health.degradation_pct / 100.0, 0.0, 1.0)
    thermal = _clamp(health.thermal_stress_pct / 100.0, 0.0, 1.0)
    noise = _clamp(perturbations.noise_pct / 100.0, 0.0, 1.0)
    drift = _clamp(perturbations.drift_pct / 100.0, 0.0, 1.0)

    rpm = profile.rated_rpm * speed * (1.0 - 0.045 * load - 0.06 * degradation)
    rpm += rng.gauss(0.0, 2.5 + 8.0 * degradation + 10.0 * noise)

    current = profile.rated_current_a * (0.35 + 0.82 * load + 0.18 * degradation)
    current += rng.gauss(0.0, 0.025 + 0.18 * noise)

    heat_from_load = 24.0 * load
    heat_from_health = 18.0 * degradation + 20.0 * thermal
    cooling_relief = 12.0 * cooling
    temperature = profile.ambient_temperature_c + heat_from_load + heat_from_health - cooling_relief
    temperature += 2.0 * (1.0 - cooling) * math.log1p(max(t, 0.0))
    temperature += rng.gauss(0.0, 0.18 + 1.8 * noise)

    rotational = abs(math.sin(2.0 * math.pi * (rpm / 60.0) * t))
    vibration = profile.nominal_vibration_g
    vibration += 0.08 * load + 0.52 * imbalance * rotational + 0.36 * degradation
    vibration += rng.gauss(0.0, 0.008 + 0.11 * noise)

    # Sensor drift is deliberately a measurement-layer effect, not machine health.
    temperature += drift * min(12.0, t * 0.04)
    vibration += drift * min(0.22, t * 0.0008)

    values: dict[str, float | None] = {
        "temperature": max(profile.ambient_temperature_c, temperature),
        "rpm": max(0.0, rpm),
        "current": max(0.0, current),
        "vibration": max(0.0, vibration),
    }

    if perturbations.dropout_sensor in values:
        values[perturbations.dropout_sensor] = None
    elif perturbations.missing_sample_pct > 0 and rng.random() < perturbations.missing_sample_pct / 100.0:
        key = rng.choice(list(values))
        values[key] = None

    return SimulationFrame(
        temperature_c=None if values["temperature"] is None else round(values["temperature"], 3),
        rpm=None if values["rpm"] is None else round(values["rpm"], 3),
        current_a=None if values["current"] is None else round(values["current"], 3),
        vibration_g=None if values["vibration"] is None else round(values["vibration"], 5),
    )
