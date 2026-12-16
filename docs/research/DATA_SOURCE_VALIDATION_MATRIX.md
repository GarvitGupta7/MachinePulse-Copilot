# Data Source and Validation Matrix

| Source | Purpose | May train/evaluate research models? | Evidence label | Key limitation |
|---|---|---:|---|---|
| Virtual Machine Environment | Product demo, integration tests, controlled robustness tests | Only for explicitly simulation-scoped experiments | Simulation-tested | Synthetic relationships are not physical validation |
| NASA C-MAPSS FD001 | Turbofan degradation / RUL benchmark | Yes, for the defined C-MAPSS prognostics task | Benchmark-tested | Does not validate RUL on arbitrary motors |
| [XJTU-SY Bearing run-to-failure dataset](https://biaowang.tech/xjtu-sy-bearing-datasets/) | Bearing-specific vibration prognostics candidate (15 run-to-failure bearings; 25.6 kHz sampled vibration) | Not integrated; potentially for bearing RUL research | Benchmark-tested, if evaluated with a bearing-held-out protocol | Predicts bearing life on its test rig, not whole-motor RUL; small cohort and accelerated test conditions |
| Rotating-machinery benchmark | Vibration diagnostics/anomaly research | Yes, after dataset lock and protocol review | Benchmark-tested | Validity is bounded by dataset/sensor domain |
| Live supported hardware | Physical telemetry and applicable validation | Only with appropriate calibration/labels/protocol | Hardware-validated | Results are specific to tested setup |

The source type must remain explicit in canonical telemetry and user-facing evidence.
