# Build 006 — Phase 1 correctness slice

Date: 2026-10-13

## Scope implemented

1. Removed the overview's numeric health index derived from simulator ground-truth controls. The UI now explicitly says that no validated health model is connected.
2. Removed ground-truth-derived rotational, thermal, signal-quality and missing-sample claims from the operational overview. The overview now presents observed temperature/vibration readings, source provenance and telemetry freshness.
3. Added WebSocket reconnection with bounded exponential backoff and visible freshness status.
4. Replaced the decorative frequency-spectrum bars with an explicit unavailable state. The current simulator emits scalar vibration summaries, which are not suitable input for FFT.
5. Defined two mutually exclusive vibration representations in the canonical event contract: scalar `magnitude`, or axis values `x`/`y`/`z`. Non-finite values are rejected.
6. Changed simulator vibration events to use `values.magnitude`, set `sampling_rate_hz` to null, and label the signal as `scalar_summary`. It no longer claims 100 Hz sampling for a scalar measurement.
7. Pinned frontend dependencies to the exact versions resolved in the existing lockfile instead of using `latest`.

## Verification

- Backend and research/simulation tests: **20 passed** using `PYTHONPATH=backend:. pytest -q backend/tests tests`.
- Frontend TypeScript check: **passed** using `tsc --noEmit -p frontend/tsconfig.json`.
- Vite production build: **not verified in this environment**. The uploaded archive contains platform-specific/incomplete optional native Rolldown dependencies; the build fails before application compilation because `@rolldown/binding-linux-x64-gnu` is unavailable. This is an environment/package issue, not proof of a source compilation failure. Re-run `npm ci` and `npm run build` on the target Windows machine after extracting the clean source package.

## Deliberately not claimed

This slice does not add trained anomaly detection, fault diagnosis, RUL inference, computed FFT, XAI, persistent incidents, benchmark replay or Maintenance Copilot. These remain backlog items.
