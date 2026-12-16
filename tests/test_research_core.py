from ml.signal_processing.features import time_domain_features
from ml.evaluation.rul import rul_metrics
from simulator.scenarios.generator import sample

def test_features(): assert time_domain_features([1,-1])["rms"] == 1.0
def test_rul_metrics(): assert rul_metrics([10,20],[12,18])["mae"] == 2.0
def test_simulator(): assert sample("m1","normal")["source"] == "simulation"
