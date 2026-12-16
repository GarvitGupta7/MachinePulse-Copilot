# Research Model API

## Registered benchmark models

`GET /api/v1/research/models` returns locally installed benchmark model metadata, including validation and official test metrics. A model can be registered in metadata while its binary artifact is unavailable; in that case `artifact_available` is false and inference returns `503`. The inference route checks the artifact SHA-256 and exact NumPy, scikit-learn and joblib versions recorded in the metadata before loading the trusted local artifact.

The current registered model is `cmapss_fd001_hist_gradient_boosting_rul`. It is trained for RUL estimation on NASA C-MAPSS FD001 turbofan trajectories only.

The registered FD001 baseline reports official test MAE 11.89 cycles and RMSE 17.00 cycles over 100 engines. These are turbofan benchmark metrics; they do not validate RUL estimates for motors or other local assets.

## Benchmark inference

`POST /api/v1/research/models/cmapss_fd001_hist_gradient_boosting_rul/predict`

Provide exactly the 24 features listed in the model metadata under `features`, using the corresponding FD001 settings and sensor units. The response returns `rul_cycles`, the benchmark scope, and `machine_telemetry_compatible: false`.

This endpoint is deliberately separate from machine telemetry. It must not be used to predict health or RUL for local motors, pumps, or hardware sensors.

## Reproducible RUL experiments

`POST /api/v1/research/experiments/run` returns `202 Accepted` with a run ID and queues the configured FD001 baseline using the checked-in YAML protocol, dataset files, deterministic engine-level validation split, and official test targets. Progress stages (protocol/dataset checks, held-out validation, and official test evaluation) are persisted in the `research_runs` table; the UI polls the history endpoint while work is active. Completion records metrics, configuration and dataset checksums. The run does not overwrite the registered model artifact.

`GET /api/v1/research/runs?run_type=experiment` returns the saved experiment history. The UI currently exposes this fixed baseline workflow; it does not accept arbitrary code or training parameters.

## Benchmark robustness evaluation

`POST /api/v1/research/robustness/run` returns `202 Accepted` with a run ID and queues evaluation of the registered model on official FD001 test engines under fixed-seed synthetic input perturbations:

- Gaussian sensor noise at 10%, 25%, and 50% of training-set sensor standard deviation
- Alternating signed sensor offsets at 10%, 25%, and 50% of training-set sensor standard deviation
- Random missing sensor channels at 5%, 15%, and 30%, replaced with the corresponding training-set median

Persisted progress exposes the clean baseline and each scenario as pending, running, or passed with its measured MAE/RMSE. The completed result reports the change from the clean test baseline for every scenario. This is a benchmark stress test, not hardware validation or proof of motor RUL robustness.

`GET /api/v1/research/runs?run_type=robustness` returns the saved robustness history. Runs fail explicitly if the installed FD001 files do not match the dataset checksums recorded with the registered model.

## Reproduce training

Install the research dependencies and run:

```powershell
python scripts/train_cmapss_fd001.py
```

The command validates the dataset, uses a deterministic engine-level holdout, evaluates at three fixed truncation fractions per held-out engine, evaluates once on the official FD001 test set, and writes the model artifact plus provenance/metrics metadata.
