# MachinePulse Copilot

A software-complete, hardware-pluggable industrial AI platform for real-time predictive maintenance, explainable decision support, and reproducible predictive-maintenance research.

## Current status - Build 008 (durable workflows + benchmark RUL baseline)

MachinePulse is under active development. The repository contains a FastAPI core, machine/device registry, persisted canonical telemetry with WebSocket broadcast, durable simulation sessions, incident workflow, and React/TypeScript frontend. A reproducible C-MAPSS FD001 RUL baseline is benchmark-tested and registered for benchmark-only inference. It is not connected to local motor telemetry; no motor-health model is claimed.

## Data architecture

`Virtual Machine Environment | Benchmark Replay | Live Hardware -> Canonical Sensor Event -> Storage/Streaming -> ML/XAI -> Alerts/Incidents -> Maintenance Copilot -> Frontend`

The sources have different evidence roles:

- **Simulation** - controlled software demonstration, integration testing, robustness experiments; labelled simulation-tested.
- **Benchmark replay** - public benchmark trajectories such as NASA C-MAPSS; model results may be benchmark-tested under the documented protocol.
- **Hardware** - optional live supported sensors; applicable results become hardware-validated only after physical testing.

Hardware is optional and must not require a core application rewrite.

## Virtual Machine Simulation Laboratory

The current simulator replaces independent named scenario presets with one stateful virtual-machine environment per machine. The operator can change load, speed, cooling, imbalance severity, degradation, thermal stress, noise, drift and missing-data behavior while telemetry streams. Machine condition and sensor perturbations are separate layers. These controls are simulator ground truth and are not model predictions.

See `docs/architecture/VIRTUAL_MACHINE_SIMULATION.md` and `docs/decisions/ADR-003-STATEFUL-VIRTUAL-MACHINE.md`.

## Research track - NASA C-MAPSS FD001

The first benchmark track targets Remaining Useful Life on NASA C-MAPSS FD001. The repository includes dataset validation, RUL target construction, engine-level holdout logic, a trained HistGradientBoosting baseline, checksummed model metadata and a benchmark-only inference API. Current official test MAE is 11.89 cycles / RMSE 17.00 under the documented 125-cycle cap. The clean distribution includes the FD001 files under `data/external/cmapss/` for reproducibility; Git intentionally ignores these raw benchmark files. Keep them unchanged and use the validation script to verify integrity.

C-MAPSS evidence is specific to the defined turbofan prognostics task and must not be presented as RUL validation for an unrelated physical motor.

## Repository map

- `backend/` FastAPI platform, persistence, streaming and runtime services
- `frontend/` React + TypeScript web application
- `ml/` reusable research-to-production ML package
- `notebooks/` first-class research notebooks
- `simulator/` simulation-related research/development utilities
- `benchmark_replay/` benchmark streaming adapters
- `research/` experiment configs, results, figures and reports
- `data/` raw/interim/processed/external data lifecycle
- `models/` trained artifacts and metadata
- `hardware/` optional firmware/adapters/calibration
- `docs/` requirements, architecture, API, research and decision records
- `infrastructure/` containers, database and deployment assets

## Run backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt -r ..\requirements-research.txt
cd ..
python -m pytest -q backend/tests tests
cd backend
python -m uvicorn app.main:app --reload
```

API docs: `http://127.0.0.1:8000/docs`

## Run frontend

```powershell
cd frontend
npm ci
npm run build
npm run dev
```

Frontend: `http://localhost:5173`

## Frontend end-to-end tests

Install the Playwright Chromium browser once, then run the isolated browser suite:

```powershell
cd frontend
npx playwright install chromium
npm run test:e2e
```

The suite starts a local backend and frontend on ports 8001 and 5174 and uses a temporary SQLite database under `frontend/test-results/`; it does not use or modify the development database. It covers navigation, machine/device management, telemetry history and CSV export, simulation and incident workflows, inactive-machine selectors, and the benchmark-only model boundary.

## Containerized local stack

With Docker Compose installed, run `docker compose up --build` from the repository root. The frontend is served at `http://127.0.0.1:5173` and proxies API/WebSocket traffic to the backend; PostgreSQL data is stored in the `machinepulse_postgres` volume. Set `POSTGRES_PASSWORD` through the local environment or an untracked `.env` file before sharing the stack. The default password is for local development only and is not a production deployment configuration.

## Research environment

```powershell
python -m pip install -r requirements-research.txt
python scripts/verify_cmapss.py
python scripts/train_cmapss_fd001.py
jupyter lab
```

The registered artifact and metrics are described in [docs/api/RESEARCH_MODELS.md](docs/api/RESEARCH_MODELS.md) and [docs/research/CMAPSS_FD001_PROTOCOL.md](docs/research/CMAPSS_FD001_PROTOCOL.md). The model is not valid for local motor telemetry.

## Documentation discipline

Every build must update relevant architecture, API, research and decision documentation alongside code and tests. Claims must distinguish implemented, simulation-tested, benchmark-tested and hardware-validated capabilities.

Use `docs/PROJECT_COMPLETION_TRACKER.md` for the repository audit, baseline verification, prioritized implementation plan and milestone status.

See `docs/architecture/DEVELOPMENT_ROADMAP.md` for the full phased plan.

## Build 006 - frontend visual system

The frontend visual language was redesigned into a light industrial engineering workspace. The original dark fixed-sidebar dashboard treatment is retired. MachinePulse now uses a product masthead, horizontal workspace navigation, restrained technical typography and light data surfaces. See `docs/architecture/FRONTEND_DESIGN_SYSTEM.md` and ADR-004.


## Build 007 - Hybrid / Blueprint UI

The frontend now uses the Hybrid Workspace visual system with a Machine Blueprint selected-asset Overview. Primary telemetry metrics include compact trend sparklines. The live workspace reserves explicit space for real signal-processing/FFT results without presenting placeholders as model evidence. See `docs/architecture/FRONTEND_DESIGN_SYSTEM.md` and `docs/decisions/ADR-005-HYBRID-BLUEPRINT-UI.md`.


## Phase 1 correctness update

The overview no longer derives a health score from hidden simulator ground-truth controls. Until a validated inference model is integrated, health assessment is explicitly shown as unavailable. Telemetry freshness is based on the latest received event. The WebSocket client reconnects with backoff. The simulator labels vibration as a scalar magnitude summary and no longer claims a 100 Hz sampling rate for that scalar. The spectrum panel explicitly explains why FFT is unavailable until sampled waveform data is implemented.


## Incident workflow

The platform now includes persistent incident records with severity, evidence snapshots, acknowledgement, maintenance-action records, resolution notes and an audit timeline. Incidents can be created manually from the current machine workspace; automated alert generation is not yet implemented and is not claimed.
