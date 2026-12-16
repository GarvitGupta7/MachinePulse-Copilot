from __future__ import annotations
import numpy as np

def time_domain_features(values: list[float]) -> dict[str, float]:
    x=np.asarray(values,dtype=float)
    if x.size == 0: raise ValueError("values must not be empty")
    rms=float(np.sqrt(np.mean(x*x)))
    peak=float(np.max(np.abs(x)))
    return {"mean":float(x.mean()),"std":float(x.std()),"rms":rms,"peak":peak,"crest_factor":peak/rms if rms else 0.0}
