# C-MAPSS FD001 Research Protocol

## Purpose
FD001 is the first MachinePulse prognostics benchmark. It is used to develop and evaluate Remaining Useful Life (RUL) methods; it is not evidence that the same RUL model is valid for a local motor or future ESP32 hardware.

## Provenance
Dataset: NASA C-MAPSS / Turbofan Engine Degradation Simulation Data Set. Provider: NASA Ames Prognostics Center of Excellence. Reference: Saxena and Goebel (2008), with the PHM08 damage-propagation work by Saxena, Goebel, Simon and Eklund.

Official repository page: https://www.nasa.gov/intelligent-systems-division/discovery-and-systems-health/pcoe/pcoe-data-set-repository/

## FD001 problem
- 100 training engine trajectories.
- 100 test engine trajectories.
- One operating condition.
- One fault mode: HPC degradation.
- Training trajectories continue to failure.
- Test trajectories stop before failure; `RUL_FD001.txt` gives the remaining cycles after each final test observation.

## Canonical columns
Each trajectory row has 26 variables: engine/unit identifier, cycle, three operational settings and 21 sensor measurements.

## Target construction
For training engine `i` at cycle `t`:

`RUL(i,t) = max_cycle(i) - t`

MachinePulse supports both uncapped linear RUL and a piecewise-linear target capped at a configured early-life value (initial protocol: 125 cycles). The cap is an experimental modelling choice and must be reported, not hidden.

## Leakage control
Validation is split by engine identifier, never by random rows. All cycles from one engine remain in one partition. Scaling, feature selection and learned preprocessing must be fit on training engines only.

## Initial baselines
1. Constant/naive RUL baseline.
2. Simple linear or regularized regression baseline.
3. Tree-based regression baseline.

More complex sequential models are justified only after these baselines are established.

## Implemented baseline
MachinePulse includes a deterministic `HistGradientBoostingRegressor` baseline, trained on the 24 operating-setting/sensor features with a 125-cycle capped RUL target. A 20% engine-level holdout (seed 42) is used for validation. Each held-out engine is evaluated at 50%, 70% and 90% observed life; the official test trajectories are evaluated once at their final recorded cycles. The artifact and checksummed metadata are written to `models/rul/` and `models/metadata/` by `python scripts/train_cmapss_fd001.py`.

Current run metrics: validation MAE 15.50 cycles / RMSE 22.03 cycles across 20 engines and 60 truncation observations; constant-median baseline MAE 47.82 / RMSE 56.75. Official FD001 test MAE is 11.89 / RMSE 17.00 across 100 engines, with targets capped at 125 cycles. These metrics describe only the specified FD001 protocol and are not motor-health performance claims.

The model is registered for the benchmark-only research inference API. `machine_telemetry_inference` is explicitly false; the model is not used by the live machine dashboard.

## Evaluation
Primary: MAE and RMSE. Additional prognostic metrics and per-engine error analysis will be added before final model claims.

## Scientific boundary
C-MAPSS is simulated turbofan run-to-failure benchmark data. Results are benchmark-tested prognostics evidence, not hardware validation and not proof of RUL transfer to unrelated machinery.
