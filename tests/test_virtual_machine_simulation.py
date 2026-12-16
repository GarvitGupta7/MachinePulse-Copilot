import random
from backend.app.simulation.engine import MachineProfile, OperatingState, HealthState, SensorPerturbations, generate_frame

P = MachineProfile()

def frame(load=45, imbalance=0, degradation=0, thermal=0, cooling=100, noise=0, drift=0, missing=0, dropout=None, t=10):
    return generate_frame(t, P, OperatingState(load, 100, cooling), HealthState(imbalance, degradation, thermal), SensorPerturbations(noise, drift, missing, dropout), random.Random(7))

def test_load_increases_current_and_temperature():
    low, high = frame(load=20), frame(load=120)
    assert high.current_a > low.current_a
    assert high.temperature_c > low.temperature_c

def test_imbalance_increases_vibration():
    healthy, imbalanced = frame(imbalance=0, t=10.013), frame(imbalance=100, t=10.013)
    assert imbalanced.vibration_g > healthy.vibration_g

def test_degradation_changes_multiple_channels():
    healthy, degraded = frame(degradation=0), frame(degradation=100)
    assert degraded.vibration_g > healthy.vibration_g
    assert degraded.temperature_c > healthy.temperature_c
    assert degraded.rpm < healthy.rpm

def test_sensor_dropout_is_measurement_layer():
    dropped = frame(dropout='current')
    assert dropped.current_a is None
    assert dropped.rpm is not None and dropped.temperature_c is not None

def test_noise_is_reproducible_with_seed():
    a, b = frame(noise=50), frame(noise=50)
    assert a == b
