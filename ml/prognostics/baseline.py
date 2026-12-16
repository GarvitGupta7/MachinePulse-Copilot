from __future__ import annotations

from collections.abc import Iterable
from collections.abc import Callable

import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor

from ml.evaluation.rul import rul_metrics
from ml.preprocessing.splits import engine_holdout_split
from ml.prognostics.rul import add_piecewise_rul, build_test_targets

FEATURE_COLUMNS = [
    "setting_1",
    "setting_2",
    "setting_3",
    *[f"sensor_{index}" for index in range(1, 22)],
]


def _cutoff_observations(
    frame: pd.DataFrame,
    observed_fractions: Iterable[float],
    cap_cycles: int,
) -> pd.DataFrame:
    observations = []
    for unit_id, trajectory in frame.groupby("unit_id", sort=True):
        final_cycle = int(trajectory["cycle"].max())
        for observed_fraction in observed_fractions:
            if not 0 < observed_fraction < 1:
                raise ValueError("observed fractions must be between 0 and 1")
            cutoff = max(1, min(final_cycle - 1, round(final_cycle * observed_fraction)))
            row = trajectory.loc[trajectory["cycle"] <= cutoff].tail(1).copy()
            row["rul"] = min(final_cycle - int(row["cycle"].iloc[0]), cap_cycles)
            row["observed_fraction"] = observed_fraction
            observations.append(row)
    if not observations:
        raise ValueError("at least one validation observation is required")
    return pd.concat(observations, ignore_index=True)


def evaluate_metrics(y_true: pd.Series, y_pred) -> dict[str, float]:
    return rul_metrics(y_true.to_numpy(), y_pred)


def train_fd001_baseline(
    train_frame: pd.DataFrame,
    test_frame: pd.DataFrame,
    test_rul: pd.Series,
    *,
    validation_fraction: float = 0.2,
    seed: int = 42,
    cap_cycles: int = 125,
    observed_fractions: tuple[float, ...] = (0.5, 0.7, 0.9),
    learning_rate: float = 0.08,
    max_iter: int = 120,
    max_leaf_nodes: int = 31,
    l2_regularization: float = 1.0,
    progress_callback: Callable[[str], None] | None = None,
) -> tuple[HistGradientBoostingRegressor, dict]:
    if cap_cycles <= 0:
        raise ValueError("cap_cycles must be positive")
    missing = (
        set(FEATURE_COLUMNS).difference(train_frame.columns)
        | set(FEATURE_COLUMNS).difference(test_frame.columns)
    )
    if missing:
        raise ValueError(f"dataset is missing model features: {sorted(missing)}")

    labeled_train = add_piecewise_rul(train_frame, cap=cap_cycles)
    fit_engines, validation_engines = engine_holdout_split(
        labeled_train,
        validation_fraction=validation_fraction,
        seed=seed,
    )
    validation_rows = _cutoff_observations(
        validation_engines,
        observed_fractions=observed_fractions,
        cap_cycles=cap_cycles,
    )
    model_parameters = {
        "learning_rate": learning_rate,
        "max_iter": max_iter,
        "max_leaf_nodes": max_leaf_nodes,
        "l2_regularization": l2_regularization,
        "early_stopping": False,
        "random_state": seed,
    }
    model = HistGradientBoostingRegressor(**model_parameters)
    model.fit(fit_engines[FEATURE_COLUMNS].to_numpy(), fit_engines["rul_piecewise"])
    validation_predictions = model.predict(validation_rows[FEATURE_COLUMNS].to_numpy())
    if progress_callback is not None:
        progress_callback("validation_scored")

    all_train = add_piecewise_rul(train_frame, cap=cap_cycles)
    test_final = (
        test_frame.sort_values(["unit_id", "cycle"])
        .groupby("unit_id", sort=True)
        .tail(1)
        .sort_values("unit_id")
    )
    test_targets = build_test_targets(test_frame, test_rul)
    test_targets["rul"] = test_targets["rul"].clip(upper=cap_cycles)
    final_model = HistGradientBoostingRegressor(**model_parameters)
    final_model.fit(all_train[FEATURE_COLUMNS].to_numpy(), all_train["rul_piecewise"])
    test_predictions = final_model.predict(test_final[FEATURE_COLUMNS].to_numpy())
    if progress_callback is not None:
        progress_callback("official_test_scored")

    baseline_prediction = float(fit_engines["rul_piecewise"].median())
    metadata = {
        "model_id": "cmapss_fd001_hist_gradient_boosting_rul",
        "version": "1.0.0",
        "status": "benchmark-tested",
        "domain": "NASA C-MAPSS FD001 simulated turbofan engines",
        "task": "remaining useful life regression",
        "target_unit": "cycles",
        "dataset": "NASA C-MAPSS FD001",
        "features": FEATURE_COLUMNS,
        "target_cap_cycles": cap_cycles,
        "split": {
            "strategy": "engine_holdout",
            "validation_fraction": validation_fraction,
            "seed": seed,
            "validation_engine_ids": sorted(
                int(unit_id) for unit_id in validation_engines["unit_id"].unique()
            ),
            "training_engine_ids": sorted(
                int(unit_id) for unit_id in fit_engines["unit_id"].unique()
            ),
            "validation_observed_fractions": list(observed_fractions),
        },
        "training": {
            "estimator": "HistGradientBoostingRegressor",
            **{
                key: value
                for key, value in model_parameters.items()
                if key != "random_state"
            },
            "random_state": seed,
            "fit_rows": int(len(all_train)),
            "train_engines": int(train_frame["unit_id"].nunique()),
        },
        "validation_metrics": {
            **evaluate_metrics(validation_rows["rul"], validation_predictions),
            "constant_median_baseline": evaluate_metrics(
                validation_rows["rul"],
                [baseline_prediction] * len(validation_rows),
            ),
            "engines": int(validation_engines["unit_id"].nunique()),
            "observations": int(len(validation_rows)),
        },
        "official_test_metrics": {
            **evaluate_metrics(test_targets["rul"], test_predictions),
            "engines": int(test_targets["unit_id"].nunique()),
        },
        "compatibility": {
            "machine_telemetry_inference": False,
            "reason": "C-MAPSS turbofan benchmark features are not compatible with local motor telemetry.",
        },
    }
    return final_model, metadata
