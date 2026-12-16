# Build 007 — Persistent incident workflow

Date: 2026-10-13

## Delivered

- Added a persistent SQLAlchemy incident model.
- Added create/list/detail APIs and status filtering.
- Added acknowledgement, maintenance-action and resolution endpoints with lifecycle guards.
- Added an append-only application-level audit timeline for incident lifecycle changes.
- Added a frontend Incidents workspace to create incidents with a snapshot of currently observed telemetry and source/freshness metadata, record actions, acknowledge, resolve and inspect the audit history.
- Added an integration test covering create → acknowledge → maintenance action → resolve → read-after-write, including rejection of actions after resolution.

## Evidence boundary

Incidents are currently created by an operator through the UI/API. This is a persistent incident workflow, not an automated alerting engine. The UI does not claim that a model detected a fault.

## Verification

- Backend + research/simulation suite: **21 passed** using `PYTHONPATH=backend:. pytest -q backend/tests tests`.
- Frontend TypeScript check: **passed** using `tsc --noEmit -p frontend/tsconfig.json`.
- Vite production bundle: **not verified** in this Linux environment because the supplied archive lacks the Linux-specific optional Rolldown native binding. The clean source package excludes platform-specific `node_modules`; use `npm ci` on the target OS, then `npm run build`.
