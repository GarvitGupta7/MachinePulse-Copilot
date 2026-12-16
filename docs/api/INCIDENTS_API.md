# Incidents API — Build 007

Base path: `/api/v1/incidents`

## Create an incident

`POST /api/v1/incidents`

Required fields: `machine_id`, `title`; optional fields: `description`, `severity` (`low`, `medium`, `high`, `critical`), `source`, and `evidence`. The machine must exist and be active. A new incident starts with status `open`.

## List and inspect

- `GET /api/v1/incidents` — newest first
- `GET /api/v1/incidents?machine_id=machine_01` — filter by machine
- `GET /api/v1/incidents?status=open` — filter by lifecycle state
- `GET /api/v1/incidents/{incident_id}` — retrieve a single incident

## Lifecycle operations

- `POST /api/v1/incidents/{incident_id}/acknowledge` — transition `open` to `acknowledged`; resolved incidents cannot be acknowledged
- `POST /api/v1/incidents/{incident_id}/actions` with `{ "action": "Inspect the coupling", "actor": "operator" }` — record a maintenance action; actions cannot be added after resolution
- `POST /api/v1/incidents/{incident_id}/resolve` with `{ "resolution": "Inspection completed", "actor": "operator" }` — transition to `resolved` and record the resolution in actions and audit history

Each record includes an evidence snapshot, maintenance actions, timestamps and an audit log. This version supports operator-created incidents. Automated alert generation, authentication and multi-user actor identity are not yet implemented.
