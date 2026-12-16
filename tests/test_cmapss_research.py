from pathlib import Path
import pandas as pd
import pytest
from ml.datasets.cmapss import CMAPSS_COLUMNS, load_fd001
from ml.prognostics.baseline import train_fd001_baseline
from ml.prognostics.rul import add_train_rul, add_piecewise_rul, build_test_targets
from ml.preprocessing.splits import engine_holdout_split


def make_frame():
    rows = []
    for unit, max_cycle in [(1, 3), (2, 2), (3, 4), (4, 3), (5, 2)]:
        for cycle in range(1, max_cycle + 1):
            rows.append([unit, cycle, 0.0, 0.0, 100.0, *[float(unit + cycle + i) for i in range(21)]])
    return pd.DataFrame(rows, columns=CMAPSS_COLUMNS)


def test_rul_is_derived_per_engine_without_cross_engine_leakage():
    frame = add_train_rul(make_frame())
    assert frame[frame.unit_id == 1].rul.tolist() == [2, 1, 0]
    assert frame[frame.unit_id == 2].rul.tolist() == [1, 0]


def test_piecewise_rul_cap_is_explicit():
    frame = make_frame()
    result = add_piecewise_rul(frame, cap=1)
    assert result.rul_piecewise.max() == 1


def test_engine_holdout_has_disjoint_units():
    train, validation = engine_holdout_split(make_frame(), validation_fraction=0.4, seed=7)
    assert set(train.unit_id).isdisjoint(set(validation.unit_id))
    assert len(set(train.unit_id) | set(validation.unit_id)) == 5


def test_test_targets_require_one_rul_per_engine():
    frame = make_frame()
    with pytest.raises(ValueError):
        build_test_targets(frame, pd.Series([10, 20]))


def test_fd001_baseline_uses_engine_holdout_and_declares_domain_boundary():
    frame = make_frame()
    test = frame[frame.unit_id <= 2].copy()
    model, metadata = train_fd001_baseline(
        frame,
        test,
        pd.Series([4, 5]),
        validation_fraction=0.2,
        seed=7,
        cap_cycles=3,
    )
    train_units = set(metadata["split"]["training_engine_ids"])
    validation_units = set(metadata["split"]["validation_engine_ids"])
    assert train_units.isdisjoint(validation_units)
    assert train_units | validation_units == set(frame.unit_id.unique())
    assert metadata["status"] == "benchmark-tested"
    assert metadata["compatibility"]["machine_telemetry_inference"] is False
    assert metadata["validation_metrics"]["observations"] == 3
    assert metadata["official_test_metrics"]["engines"] == 2
    assert model.predict(test.iloc[-1:][metadata["features"]].to_numpy()).shape == (1,)


def test_fd001_loader_validates_files(tmp_path: Path):
    train = make_frame()
    test = train[train.unit_id <= 2].copy()
    train.to_csv(tmp_path / 'train_FD001.txt', sep=' ', header=False, index=False)
    test.to_csv(tmp_path / 'test_FD001.txt', sep=' ', header=False, index=False)
    pd.Series([5, 7]).to_csv(tmp_path / 'RUL_FD001.txt', sep=' ', header=False, index=False)
    ds = load_fd001(tmp_path)
    assert ds.train.unit_id.nunique() == 5
    assert ds.test.unit_id.nunique() == 2
    assert ds.test_rul.tolist() == [5, 7]
