from __future__ import annotations
import numpy as np

def rul_metrics(y_true, y_pred):
    a=np.asarray(y_true,dtype=float); b=np.asarray(y_pred,dtype=float)
    if a.shape != b.shape or a.size == 0: raise ValueError("matching non-empty arrays required")
    e=a-b
    return {"mae":float(np.mean(np.abs(e))),"rmse":float(np.sqrt(np.mean(e**2)))}
