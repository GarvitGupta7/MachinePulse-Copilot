# Build 002 API Surface

## Machine management
- POST /api/v1/machines
- GET /api/v1/machines
- GET /api/v1/machines/{machine_id}
- PATCH /api/v1/machines/{machine_id}
- DELETE /api/v1/machines/{machine_id} (soft deactivation)

## Device registry
- POST /api/v1/devices
- GET /api/v1/devices
- PATCH /api/v1/devices/{device_id}

## Telemetry
- POST /api/v1/telemetry
- GET /api/v1/telemetry/{machine_id}

Telemetry ingestion validates the machine, registered device, and source mode before persistence.

## Scenario simulation
- GET /api/v1/simulation/scenarios
- POST /api/v1/simulation/sessions
- GET /api/v1/simulation/sessions
- DELETE /api/v1/simulation/sessions/{session_id}

Supported scenarios: normal, imbalance, overheating, excessive load, sensor noise, sensor drift, missing sensor, gradual degradation, sudden failure.

## Real-time stream
- WS /api/v1/ws/telemetry/{machine_id}

Active simulation sessions persist canonical telemetry and broadcast the same normalized event payload over the machine WebSocket channel.

> **Historical note:** The named-scenario simulator described above was superseded in Build 005 by the stateful Virtual Machine Simulation Laboratory. See `SIMULATION_API.md` and ADR-003 for the active contract.
