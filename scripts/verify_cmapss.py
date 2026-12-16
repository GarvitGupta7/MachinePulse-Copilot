from pathlib import Path
import sys

root = Path(__file__).resolve().parents[1]
if str(root) not in sys.path:
    sys.path.insert(0, str(root))

from ml.datasets.cmapss import load_fd001
from ml.prognostics.rul import add_train_rul

data = load_fd001(root / "data" / "external" / "cmapss")
train = add_train_rul(data.train)
print(f"FD001 train rows: {len(train):,}")
print(f"FD001 train engines: {train['unit_id'].nunique()}")
print(f"FD001 test rows: {len(data.test):,}")
print(f"FD001 test engines: {data.test['unit_id'].nunique()}")
print(f"RUL targets: {len(data.test_rul)}")
print(f"Training RUL range: {train['rul'].min()}..{train['rul'].max()}")
