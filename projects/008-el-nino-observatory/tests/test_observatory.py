import calendar
from datetime import datetime, timedelta
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from observatory import *

def test_season_weighting_and_no_incomplete_target():
    d={(2020,12):3,(2021,1):1,(2021,2):5,(2022,12):8}
    assert season_values(d,"DJF","temperature")=={2020:(3*31+31+5*28)/90}
    assert season_values(d,"DJF","precipitation")=={2020:9}

def test_analogue_no_future_leakage():
    series={y:float(y%5) for y in range(1900,2028)}
    oni={y:1.6 for y in range(1950,2028)}
    a=analogue_model(series,oni,2026)
    series[2026]=100000;series[2027]=-100000
    b=analogue_model(series,oni,2026)
    assert a==b
    assert max(a["analogue_years"])<2026
    assert max(a["hindcast_years"])<2026

def test_skill_gate_and_minimum_count():
    data={y:5. for y in range(1900,2027)}
    oni={y:1.7 for y in range(2021,2027)}
    m=analogue_model(data,oni,2026)
    assert m["estimate"]==5 and not m["skill_gate"]
    assert "insufficient" in analogue_model(data,{2026:1.7},2026)["status"]

def test_precipitation_hour_ending_and_depth_units():
    t=datetime(2026,12,14)
    times=[(t+timedelta(hours=i)).strftime("%Y-%m-%dT%H:%M") for i in range(25)]
    values=[100]+[1]*24
    doc={"hourly":{"time":times,"precipitation":values,"snowfall":values,"snow_depth":[0.12]*25}}
    s=day_summary(doc,"2026-12-14",("precipitation","snowfall","snow_depth"))
    assert s=={"precipitation":24,"snowfall":24,"snow_depth":12}
    doc["hourly"]["precipitation"][2]=None
    assert day_summary(doc,"2026-12-14",("precipitation",))["precipitation"] is None

def test_ensemble_min_members():
    t=datetime(2026,12,14)
    times=[(t+timedelta(hours=i)).strftime("%Y-%m-%dT%H:%M") for i in range(25)]
    h={"time":times,"snowfall":[1]*25}
    assert ensemble_day({"hourly":h},"2026-12-14")["snow_ge_1cm_member_fraction"] is None
    for i in range(1,21): h[f"snowfall_member{i:02d}"]=[1 if i<=9 else 0]*25
    x=ensemble_day({"hourly":h},"2026-12-14")
    assert x["valid_snow_members"]==21 and x["snow_ge_1cm_member_fraction"]==10/21

def test_real_snapshot_hashes_and_results():
    import gzip,hashlib,json
    base=Path(__file__).resolve().parents[1]/"runs/2026-12-13"
    d=json.loads((base/"latest.json").read_text())
    hashes={hashlib.sha256(gzip.decompress(f.read_bytes())).hexdigest() for f in (base/"raw").glob("*.gz")}
    assert hashes=={s["sha256"] for s in d["sources"]}|{s["sha256"] for loc in d["sites"] for s in loc["sources"]}
    assert d["son_oni"]==2.73
    assert len(d["sites"])==9 and len(d["seasonal"])==12 and all(len(s["days"])==7 for s in d["sites"])
    assert all(not s["model"]["skill_gate"] for s in d["seasonal"])
    assert parse_met(gzip.decompress((base/"raw/Wales-temperature.txt.gz").read_bytes()).decode())[(2026,11)]==5.8
