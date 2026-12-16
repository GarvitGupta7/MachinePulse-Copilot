# Telemetry Event API

## Ingest

`POST /api/v1/events` accepts a canonical `SensorEvent` and returns `202 Accepted` after persistence. The response includes the assigned `event_id` and the accepted payload.

The referenced machine and device must exist and be active, and the payload source must match the registered device source. Invalid references return `404`; source mismatches return `422`. Both `/api/v1/events` and `/api/v1/telemetry` use the same validation and persistence service.

Persisted events are returned by `GET /api/v1/telemetry/{machine_id}`. Accepted events are broadcast to connected clients at `/api/v1/ws/telemetry/{machine_id}` after the database commit succeeds. A disconnected WebSocket does not prevent event persistence.

## Evidence and validation

Vibration payloads retain the canonical distinction between scalar magnitude summaries and axis values. The `source` field (`simulation`, `replay`, or `hardware`) is preserved in storage and in the broadcast payload. Simulation-derived evidence remains labelled `simulation-tested`; ingesting an event does not imply a trained model or automated diagnosis.

## Sampled vibration and spectrum

For high-rate input, send 32–32768 signed axis samples in one vibration event using `metadata.signal_representation: "waveform_window"`, `metadata.axis` (`x`, `y`, or `z`), `metadata.samples`, a positive `sampling_rate_hz`, and a `timestamp` for the first sample. `values` must contain only the window RMS magnitude. The dashboard also accepts one signed axis sample per event with representation `waveform_sample`, but batched windows are preferred. Events must have contiguous acquisition timestamps at the declared rate; the client rejects gaps or rate mismatches, then computes a Hann-windowed single-sided amplitude spectrum. Scalar summaries and multi-axis aggregate events are not interpreted as waveforms.

The virtual-machine simulator currently emits scalar summaries, not sampled waveforms. When no eligible measured window is available, the Spectrum tab shows a clearly labelled synthetic demo derived from current simulated RPM and vibration magnitude; it is not physical motor evidence.
