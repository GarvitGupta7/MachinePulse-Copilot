# Simulation API

The simulator is a stateful Virtual Machine Environment, not a set of independent fault presets.
Session state and controls are stored in the application database.

## Start
`POST /api/v1/simulation/sessions`

The request identifies a machine/device and may configure machine profile, operating state, health state, sensor perturbations and stream interval. Omitted groups use conservative development defaults.

## Update live state
`PATCH /api/v1/simulation/sessions/{session_id}`

Updates operating, health or perturbation state without creating a second contradictory simulation for the same machine.

## Inspect
- `GET /api/v1/simulation/capabilities`
- `GET /api/v1/simulation/sessions`

## Stop
`DELETE /api/v1/simulation/sessions/{session_id}`

## Restart behavior
Active simulation workers are paused and persisted during a clean backend shutdown. On startup, previously running sessions are restored as `paused`; operators can inspect them through `GET /api/v1/simulation/sessions` and explicitly resume them with `POST /api/v1/simulation/sessions/{session_id}/resume`. Stopped sessions remain in the session history.

## Evidence boundary
Generated telemetry has `source=simulation` and metadata `validation_status=simulation-tested`. Ground-truth control values are intentionally not copied into canonical telemetry payloads as predictive evidence.
