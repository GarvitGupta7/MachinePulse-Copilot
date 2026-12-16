from __future__ import annotations
import math, random
from datetime import datetime, timezone

def sample(machine_id:str, scenario:str="normal", t:float=0.0):
    if scenario not in {"normal","imbalance","overheating","excessive_load","sensor_noise"}: raise ValueError("unsupported scenario")
    temp=55+2*math.sin(t/15); rpm=1450+8*math.sin(t/5); current=4.2+.15*math.sin(t/7); vib=.12+.02*math.sin(t*3)
    if scenario=="imbalance": vib+=.32*abs(math.sin(t*5));
    if scenario=="overheating": temp+=min(30,t*.2)
    if scenario=="excessive_load": current+=2.0; rpm-=120
    if scenario=="sensor_noise": vib+=random.gauss(0,.12); temp+=random.gauss(0,2)
    return {"machine_id":machine_id,"timestamp":datetime.now(timezone.utc).isoformat(),"source":"simulation","scenario":scenario,"temperature_c":round(temp,3),"rpm":round(rpm,3),"current_a":round(current,3),"vibration_g":round(vib,4)}
