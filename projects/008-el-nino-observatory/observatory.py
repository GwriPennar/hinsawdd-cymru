"""Hinsawdd Cymru 008: experimental seasonal analogues and independent weather synthesis."""
from __future__ import annotations

import argparse
import calendar
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone, timedelta
import gzip
import hashlib
import json
import math
from pathlib import Path
import re
from statistics import mean, median
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
MET = "https://www.metoffice.gov.uk/pub/data/weather/uk/climate/datasets"
ONI = "https://www.cpc.ncep.noaa.gov/data/indices/oni.ascii.txt"
FORECAST = "https://api.open-meteo.com/v1/forecast"
ENSEMBLE = "https://ensemble-api.open-meteo.com/v1/ensemble"
# Representative points, not a national or regional gridded average.
SITES = [
    ("Abertawe / Swansea",51.621,-3.943, None),
    ("Caerdydd / Cardiff",51.481,-3.179,None),
    ("Aberystwyth",52.415,-4.082,None),
    ("Wrecsam / Wrexham",53.046,-2.992,None),
    ("Bangor",53.228,-4.129,None),
    ("Pen y Fan (summit proxy)",51.884,-3.436,886),
    ("London",51.507,-0.128,None),
    ("Edinburgh",55.953,-3.188,None),
    ("Belfast",54.597,-5.930,None),
]
VARIABLES = ("temperature_2m","precipitation","snowfall","snow_depth",
             "temperature_850hPa","temperature_500hPa","geopotential_height_500hPa",
             "surface_temperature","soil_temperature_0_to_10cm","freezing_level_height",
             "wind_gusts_10m","visibility","pressure_msl")
ENSEMBLE_VARS = ("temperature_2m","precipitation","snowfall","snow_depth")
MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()
STRONG = 1.5
MIN_ANALOGUES = 4

def fetch(url, out, name):
    with urlopen(Request(url,headers={"User-Agent":"Hinsawdd-Cymru/008 (open research)"}),timeout=60) as r:
        body = r.read()
    (out / (name + ".gz")).write_bytes(gzip.compress(body,mtime=0))
    return body, {"url":url,"retrieved_utc":datetime.now(timezone.utc).isoformat(),
                  "sha256":hashlib.sha256(body).hexdigest(),"bytes":len(body)}

def parse_met(text):
    lines = text.splitlines()
    ix = next(i for i,l in enumerate(lines) if l.strip().startswith("year"))
    matches = list(re.finditer(r"\S+",lines[ix]))
    if [m.group() for m in matches[:13]] != ["year",*MONTHS]:
        raise ValueError("Unexpected Met Office header")
    ends = [m.end() for m in matches[:13]]
    result = {}
    for line in lines[ix+1:]:
        if not line[:ends[0]].strip().isdigit(): continue
        year = int(line[:ends[0]])
        for month,(a,b) in enumerate(zip(ends,ends[1:]),1):
            value=line[a:b].strip()
            if value not in ("","---","NaN"):
                key=(year,month)
                if key in result: raise ValueError("Duplicate monthly value")
                number=float(value)
                if not math.isfinite(number): raise ValueError("Non-finite monthly value")
                result[key]=number
    if not result: raise ValueError("Empty monthly series")
    start,end=min(result),max(result)
    expected={(y,m) for y in range(start[0],end[0]+1) for m in range(1,13) if start <= (y,m) <= end}
    if result.keys()!=expected: raise ValueError("Gap in Met Office monthly series")
    return result

def parse_oni(text):
    result={}
    for line in text.splitlines():
        fields=line.split()
        if len(fields)==4 and fields[0]=="SON":
            y=int(fields[1]); x=float(fields[3])
            if y in result or not math.isfinite(x): raise ValueError("Invalid ONI")
            result[y]=x
    if not result: raise ValueError("No SON ONI records")
    return result

def season_values(data,season,kind):
    result={}
    for y in range(min(k[0] for k in data),max(k[0] for k in data)+1):
        dates={"DJF":((y,12),(y+1,1),(y+1,2)),
               "JFM":((y+1,1),(y+1,2),(y+1,3)),
               "MAM":((y+1,3),(y+1,4),(y+1,5))}[season]
        if all(d in data for d in dates):
            days=[calendar.monthrange(*d)[1] for d in dates]
            vals=[data[d] for d in dates]
            result[y]=sum(v*n for v,n in zip(vals,days))/sum(days) if kind=="temperature" else sum(vals)
    return result

def previous_normal(series,y):
    values=[series[k] for k in range(y-30,y) if k in series]
    return mean(values) if len(values)==30 else None

def analogue_model(series,oni,current):
    """Use prior 30-season normals, prior strong SON years only, no look-ahead."""
    def training(y):
        return [(k,series[k]-previous_normal(series,k)) for k in sorted(oni)
                if k<y and oni[k]>=STRONG and k in series and previous_normal(series,k) is not None]
    def estimate(y):
        samples=training(y); normal=previous_normal(series,y)
        if normal is None or len(samples)<MIN_ANALOGUES: return None
        # Shrink noisy analogue mean toward zero (climatology); fixed 5 pseudo-events.
        adjustment=sum(v for _,v in samples)/(len(samples)+5)
        return normal,adjustment,samples
    cases=[]
    for y in sorted(oni):
        if y>=current or y not in series or oni[y]<STRONG: continue
        est=estimate(y)
        if est is not None:
            normal,adj,_=est
            cases.append((y,abs(series[y]-normal),abs(series[y]-normal-adj)))
    est=estimate(current)
    if est is None or oni.get(current,-math.inf)<STRONG: return {"status":"insufficient strong-SON analogues or current SON not strong/available"}
    normal,adj,samples=est
    baseline=mean(x[1] for x in cases) if cases else None
    model=mean(x[2] for x in cases) if cases else None
    skill=bool(len(cases)>=5 and baseline is not None and model<baseline)
    return {"status":"experimental; hindcast MAE improved" if skill else "experimental; no demonstrated skill over climatology",
            "normal":normal,"estimate":normal+adj,"adjustment":adj,
            "analogue_years":[k for k,_ in samples],"analogue_anomalies":[v for _,v in samples],
            "hindcast_years":[k for k,_,_ in cases],"baseline_mae":baseline,"model_mae":model,
            "skill_gate":skill}

def complete(values):
    return all(isinstance(v,(int,float)) and math.isfinite(v) for v in values)

def aggregate(values,op):
    return op(values) if len(values)==24 and complete(values) else None

def day_summary(doc, day, vars_, member=""):
    h=doc["hourly"]; indexes=[i for i,t in enumerate(h["time"]) if t[:10]==day]
    # Preceding-hour totals: use 01:00 through next midnight, not 00:00 through 23:00.
    next_day=(datetime.fromisoformat(day)+timedelta(days=1)).date().isoformat()
    accum=[i for i,t in enumerate(h["time"]) if (t[:10]==day and t[11:]!="00:00") or t==next_day+"T00:00"]
    result={}
    ops={"precipitation":sum,"snowfall":sum,"snow_depth":max,"wind_gusts_10m":max,
         "visibility":min,"freezing_level_height":min,"surface_temperature":min,
         "soil_temperature_0_to_10cm":min}
    for var in vars_:
        key=var+member
        ii=accum if var in ("precipitation","snowfall") else indexes
        values=[h.get(key,[None]*len(h["time"]))[i] for i in ii]
        result[var]=aggregate(values,ops.get(var,mean))
    if result.get("snow_depth") is not None: result["snow_depth"]*=100 # m to cm
    return result

def ensemble_day(doc,day):
    suffixes=sorted(k[len("snowfall"):] for k in doc["hourly"] if re.fullmatch(r"snowfall_member\d+",k))
    if "snowfall" in doc["hourly"]: suffixes=["",*suffixes]
    members=[day_summary(doc,day,ENSEMBLE_VARS,s) for s in suffixes]
    values=[m["snowfall"] for m in members if m["snowfall"] is not None]
    return {"valid_snow_members":len(values),"expected_snow_members":len(suffixes),
            "snow_ge_1cm_member_fraction":sum(v>=1 for v in values)/len(values) if len(values)>=20 else None,
            **{v+"_median":median(a) if len(a)>=20 else None for v in ENSEMBLE_VARS
               for a in [[m[v] for m in members if m[v] is not None]]}}

def forecast_site(site, days, raw):
    name,lat,lon,elev=site
    p={"latitude":lat,"longitude":lon,"timezone":"GMT","forecast_days":9,"wind_speed_unit":"kmh"}
    if elev is not None: p["elevation"]=elev
    label=re.sub(r"[^a-z0-9]+","-",name.lower()).strip("-")
    f,fp=fetch(FORECAST+"?"+urlencode({**p,"models":"gfs_seamless","hourly":",".join(VARIABLES)}),raw,label+"-gfs.json")
    e,ep=fetch(ENSEMBLE+"?"+urlencode({**p,"models":"gfs025","hourly":",".join(ENSEMBLE_VARS)}),raw,label+"-gefs.json")
    f,e=json.loads(f),json.loads(e)
    expected={"temperature_2m":"°C","precipitation":"mm","snowfall":"cm","snow_depth":"m",
              "temperature_850hPa":"°C","temperature_500hPa":"°C","geopotential_height_500hPa":"m",
              "surface_temperature":"°C","soil_temperature_0_to_10cm":"°C","freezing_level_height":"m",
              "wind_gusts_10m":"km/h","visibility":"m","pressure_msl":"hPa"}
    for var in VARIABLES:
        if f["hourly_units"].get(var)!=expected[var]: raise ValueError(f"Unexpected unit: {var}")
    if any(e["hourly_units"].get(v)!=expected[v] for v in ENSEMBLE_VARS): raise ValueError("Unexpected ensemble unit")
    daily=[{"date":d,"gfs":day_summary(f,d,VARIABLES),"gefs":ensemble_day(e,d)} for d in days]
    if any(x["gfs"]["temperature_2m"] is None or x["gfs"]["precipitation"] is None for x in daily):
        raise ValueError(f"Missing mandatory forecast values for {name}")
    return {"name":name,"requested_lat":lat,"requested_lon":lon,"returned_elevation_m":f["elevation"],
            "ensemble_elevation_m":e["elevation"],"days":daily,"sources":[fp,ep]}

def fmt(x,n=1):
    return "—" if x is None else f"{x:.{n}f}"

def render_report(report):
    lines=["# Rhagolwg El Niño / El Niño outlook – "+report["as_of"][:10],"",
           "**Experimental independent synthesis.** Not an official forecast; not a mountain travel decision tool.",
           "",f"NOAA CPC SON {report['season_year']} ONI: **{fmt(report['son_oni'],2)} °C** (historical ONI, not a single-month Niño-3.4 value).",
           "","## Seasonal analogue experiment",
           "", "Prior strong SON ONI years (≥1.5°C), trailing 30-season normal, shrunk analogue anomaly. Hindcast uses only data from earlier years. Exact snowfall cannot be inferred from this model.",
           "","| Region | Period | Variable | Normal | Experimental estimate | Prior analogues | Hindcast n | MAE normal / analogue | Skill gate |",
           "|---|---|---|---:|---:|---:|---:|---:|---|"]
    for row in report["seasonal"]:
        a=row["model"]; unit="°C" if row["variable"]=="temperature" else "mm"
        lines.append(f"| {row['region']} | {row['period']} | {row['variable']} ({unit}) | {fmt(a.get('normal'))} | {fmt(a.get('estimate'))} | {len(a.get('analogue_years',[]))} | {len(a.get('hindcast_years',[]))} | {fmt(a.get('baseline_mae'))} / {fmt(a.get('model_mae'))} | {'PASS (limited retrospective test)' if a.get('skill_gate') else 'Not demonstrated'} |")
    lines+=["","These are whole-season experimental estimates, including elapsed portions of a season; not official probabilities. No passing gate establishes causal attribution or reliable operational skill.",
            "","## Seven-day forecast: representative locations","","GFS/GEFS via Open-Meteo. GFS daily precipitation is mm water equivalent; snowfall is estimated fresh snow (cm), snow depth is lying snow (cm). GEFS fraction is uncalibrated, not probability of safe hiking.",
            "","| Location | Mean 2m °C | Precip mm | Fresh snow cm | Max depth cm | Min 850 hPa daily mean °C | Max GEFS member fraction ≥1cm/day |",
            "|---|---:|---:|---:|---:|---:|---:|"]
    for s in report["sites"]:
        g=[d["gfs"] for d in s["days"]]; e=[d["gefs"]["snow_ge_1cm_member_fraction"] for d in s["days"]]
        def across(k,op):
            vals=[d[k] for d in g]; return op(vals) if complete(vals) else None
        p=max(e)*100 if complete(e) else None
        lines.append(f"| {s['name']} | {fmt(across('temperature_2m',mean))} | {fmt(across('precipitation',sum))} | {fmt(across('snowfall',sum))} | {fmt(across('snow_depth',max))} | {fmt(across('temperature_850hPa',min))} | {fmt(p,0)}% |".replace("—%","—"))
    lines+=["","All daily values including 500 hPa temperature and height, pressure, soil/surface temperature, freezing level, gusts and visibility are in [latest.json](latest.json). Summit proxy is downscaled model output, not summit observations or a substitute for the [Met Office mountain forecast](https://weather.metoffice.gov.uk/specialist-forecasts/mountain/brecon-beacons).","","## Official comparison",
            "", "Consult the current [Met Office three-month outlook](https://www.metoffice.gov.uk/services/government/contingency-planners) and [NOAA ENSO diagnostic discussion](https://www.cpc.ncep.noaa.gov/products/analysis_monitoring/enso_advisory/ensodisc.shtml). The weekly briefing separately checks the issue dates and text. No official probability is automatically copied or substituted for the model.",
            "", "Forecast valid dates: "+report["days"][0]+" to "+report["days"][-1]+". Retrieval timestamps, URLs, hashes, per-day member counts and all model estimates are in latest.json. Missing values are null, never zero."]
    return "\n".join(lines)+"\n"

def run(output):
    now=datetime.now(timezone.utc)
    dates=[(now.date()+timedelta(days=i)).isoformat() for i in range(1,8)]
    year=now.year if now.month>=10 else now.year-1
    output.mkdir(parents=True,exist_ok=False)
    raw=output/"raw";raw.mkdir()
    body,provenance=fetch(ONI,raw,"oni.txt")
    oni=parse_oni(body.decode()); results=[]; sources=[provenance]
    for region in ("Wales","UK"):
        for kind,path in (("temperature","Tmean"),("precipitation","Rainfall")):
            body,source=fetch(f"{MET}/{path}/date/{region}.txt",raw,region+"-"+kind+".txt")
            text=body.decode(); dat=parse_met(text)
            source["source_last_updated"]=next(l[13:].strip() for l in text.splitlines() if l.startswith("Last updated"))
            source["latest_month"]="%04d-%02d"%max(dat); sources.append(source)
            for period in ("DJF","JFM","MAM"):
                model=analogue_model(season_values(dat,period,kind),oni,year)
                results.append({"region":region,"variable":kind,"period":period,"model":model})
    with ThreadPoolExecutor(max_workers=3) as pool:
        sites=list(pool.map(lambda s:forecast_site(s,dates,raw),SITES))
    report={"schema_version":1,"as_of":now.isoformat(),"season_year":year,"son_oni":oni.get(year),
            "days":dates,"sources":sources,"seasonal":results,"sites":sites}
    (output/"latest.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
    (output/"OUTLOOK.md").write_text(render_report(report))
    return report

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    run(args.output)
