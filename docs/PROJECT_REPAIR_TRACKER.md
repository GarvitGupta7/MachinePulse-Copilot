# MachinePulse Repair and UI Tracker

Updated: 2026-12-06

## Verification summary

| Check | Result |
|---|---|
| Backend startup and research model API | Passed on the restarted shared app backend; `GET /api/v1/research/models` returned registered metadata and an available artifact |
| Backend/research tests | 26 passed after the current model/configuration changes |
| Frontend TypeScript check and production build | Passed after isolating research-registry errors from core refresh |
| C-MAPSS FD001 data validation | Passed: 20,631 training rows / 100 engines, 13,096 test rows / 100 engines, 100 RUL targets |
| C-MAPSS baseline | Regenerated from the YAML protocol config; validation MAE 15.50 / RMSE 22.03; official test MAE 11.89 / RMSE 17.00 cycles |
| CI/deployment configuration | Compose and CI YAML parsed successfully; Docker is unavailable locally, so image builds and Compose startup remain unverified |
| Browser-tested workflows | 8 Playwright end-to-end tests passed, covering navigation, machine/device management, telemetry history/CSV download, simulation controls, incident lifecycle, benchmark model scope and research API failure isolation |
| Reported “Not Found” | Reproduced on the shared browser: the old backend on port 8000 returned 404 for `/api/v1/research/models`. Restarted with current code; API now returns 200 and the benchmark model card renders |

## Audited and repaired interactions

| Area | Behavior now available | Verification/status |
|---|---|---|
| Global navigation | Overview, assets, research, telemetry, simulation, connections and incidents | Browser verified |
| Workspace navigation and tabs | Overview links route to workspaces; machine tabs filter active state; telemetry tabs show live/spectrum/history/quality; simulation tabs show environment/ground truth/telemetry; connection tabs filter by source; incident tabs filter status; research tabs show capability status | Browser-verified across the available tabs |
| Machine registry | Search, create, edit, select, and confirm/deactivate | Create/edit/deactivate and Active/Inactive filters verified; inactive machines are excluded from the active-machine selector |
| Device registry | Search, create, confirm/deactivate, and source filters | Create/deactivate and Simulation/Hardware/Benchmark replay filters verified |
| Telemetry | Refresh, live stream, persisted history, quality summary, CSV export, canonical event ingest | Event API commits events and broadcasts to matching machine WebSocket clients; API test passed. Export generated a CSV Blob with the expected filename/header/rows |
| Simulation | Start, operating controls, pause, resume, reset, stop; ground-truth and telemetry views | Browser-verified, including a changed load control; backend restart test confirms persisted state restores paused with elapsed time and controls |
| Incidents | Create with evidence, acknowledge, record action, resolve with note, status filters | Full lifecycle verified in browser; created audit incident was resolved |
| Feedback | Busy/disabled states and success/error messages for actions | Key success feedback observed; research registry failures are shown in Research/Models without taking core status offline |
| Responsive styling | New petrol/teal/mint visual system, responsive navigation and layouts | Build verified; viewport check performed during navigation repair |
| C-MAPSS RUL research | Train, engine-holdout validation, official test evaluation, metadata, artifact checksum and benchmark-only API | Reproduction command and API tests pass; UI explicitly says the model is incompatible with local motor telemetry |

## Remaining work / honest limitations

- The automated browser suite passes; keyboard navigation and all invalid-input/error cases are not exhaustively covered.
- The C-MAPSS model is a turbofan benchmark model only; representative labeled motor data is still needed for a valid local motor-health model.
- General experiment scheduling/comparison remains incomplete beyond the reproducible FD001 baseline.
- The UI connects to the configured backend and WebSocket in local development; production URL configuration/deployment has not been validated.
- CI and a PostgreSQL-backed Compose deployment are configured, but container builds and end-to-end startup cannot be validated locally because Docker is unavailable.
- Research protocol/configuration utilities exist, but benchmark experiment execution/tracking is not implemented.
- No local motor-compatible anomaly, fault diagnosis, RUL or health model is connected; the registered RUL model is benchmark-only.
- No waveform-based FFT is available; scalar vibration is not a waveform.
- Automated alert generation and Maintenance Copilot are not implemented.
- Hardware validation is not claimed.
- The frontend is still concentrated in `main.tsx`; extracting reusable components remains follow-up work.
- Production same-origin API/WebSocket routing is configured in the containerized frontend but has not been runtime-verified locally.

## Priorities

1. Expand automated frontend coverage for keyboard navigation and invalid-input/error cases where practical.
2. Verify container builds and Compose startup in CI before claiming production readiness.
3. Extract repeated UI fragments into tested components and improve keyboard/modal accessibility.
4. Implement research execution and model capabilities only when supported by actual experiments/artifacts.
5. Add automated alerting and maintenance knowledge features as separate milestones with evidence-grounded APIs.
