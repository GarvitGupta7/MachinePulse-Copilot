# Canonical Sensor Event Contract

All simulation, benchmark replay and supported hardware telemetry must normalize into the same event contract before entering core processing.

Required fields: device_id, machine_id, timestamp, source, sensor_type, unit, values.
Optional fields: sampling_rate_hz, metadata.

`source` is one of `simulation`, `replay`, `hardware`.

This contract guarantees software-level pluggability. It does not imply predictive validity transfers across machines, sensors or datasets; calibration/configuration/retraining may still be required.


## Vibration representation rule (Phase 1 correctness update)

A vibration event must use exactly one representation:

- **Scalar summary:** `values: {"magnitude": 0.42}` with `unit: "g"` (or another explicitly documented unit). This is a summary measurement, not a waveform. `sampling_rate_hz` must be omitted/null unless it genuinely describes sampled data.
- **Axis measurement:** one or more of `values.x`, `values.y`, `values.z` for an axis-aligned measurement. Axis samples alone do not imply a full waveform.

Do not label a scalar summary as a 100 Hz waveform. FFT/frequency-domain analysis is only valid when an appropriately sampled, time-ordered signal window is available and its sampling rate is known. The current virtual-machine simulator emits scalar vibration summaries, so the UI must not treat them as physical waveform data or as a model-derived health score.

For measured FFT input, send a bounded sample window in one vibration event: set `metadata.signal_representation` to `waveform_window`, `metadata.axis` to the sampled x/y/z axis, `metadata.samples` to 32–32768 signed samples, `sampling_rate_hz` to the acquisition rate, and `timestamp` to the first sample time. `values` contains only the window RMS as `magnitude`. The dashboard buffers only timestamp-contiguous windows whose timing agrees with the declared rate. A `waveform_sample` event with one signed axis sample is also accepted for streaming integrations, but batched windows are preferred for high-rate sensors. Do not send one summary per slow telemetry interval with a high-frequency sample-rate claim.

The spectrum page may also show an explicitly labelled **synthetic waveform demo** generated from the simulator's RPM and scalar vibration magnitude. This is a visualization/example only: it is not measured telemetry, physical validation, a fault diagnosis, or an input to an RUL model.
