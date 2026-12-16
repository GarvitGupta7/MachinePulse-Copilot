# Virtual Machine Simulation Architecture

## Status
Implemented in Build 005 as a **simulation-tested software environment**. It is not a validated digital twin and it is not benchmark evidence.

## Purpose
The simulator provides a controllable source of coherent telemetry for product demonstrations, streaming/integration tests, UI development, robustness experiments, and later closed-loop evaluation of trained models. Benchmark datasets remain the source of defensible model-development evidence.

## Model
Each simulation session represents one virtual machine state. The state is separated into four layers:

1. **Machine profile** - rated RPM/current and nominal/ambient sensor baselines.
2. **Operating state** - load, speed command, and cooling efficiency.
3. **Health state** - imbalance severity, degradation severity, and thermal stress.
4. **Sensor perturbations** - noise, drift, missing samples, and explicit sensor dropout.

Telemetry is generated from relationships between these variables rather than independent named scenario presets. Increasing load affects current and temperature; degradation affects vibration, temperature and RPM; imbalance adds rotational vibration; cooling changes thermal behavior. Sensor perturbations are applied after the machine-state relationships so machine condition and data-quality faults remain conceptually separate.

## Scientific boundary
The control values are simulator ground truth. They MUST NOT be supplied as predictive-model input when evaluating whether a model detects abnormal behavior. A model should receive only the resulting telemetry/features. Simulator results must be labelled `simulation-tested` and must not be reported as physical observations or benchmark validation.

## Runtime flow
`Virtual machine state -> telemetry generator -> canonical SensorEvent -> persistence + WebSocket -> frontend / future inference`

## API
- `GET /api/v1/simulation/capabilities` - describes supported controls and validation status.
- `POST /api/v1/simulation/sessions` - starts one environment for a machine.
- `PATCH /api/v1/simulation/sessions/{id}` - changes operating/health/perturbation state while streaming.
- `GET /api/v1/simulation/sessions` - lists session state.
- `DELETE /api/v1/simulation/sessions/{id}` - stops a session.

Only one running simulation environment is allowed per machine.
