# 008 • Arsyllfa El Niño / El Niño Observatory

**Experimental research and weekly weather synthesis for Wales and the UK.** Independent of the Met Office and NOAA.

[Latest weekly outlook](published/OUTLOOK.md) · [Machine-readable forecast](published/latest.json) · [Method and sources](METHODOLOGY.md) · [Run archive](runs/)

![Wales forecast, days 1–7](published/wales_forecast.png)

## Research question

Does an intense El Niño materially improve our ability to predict Welsh and UK winter and spring temperature or precipitation beyond local climatology? Which atmospheric signals translate into actual changes in Welsh weather?

Three deliberately separate layers:

- **Official seasonal outlook:** NOAA CPC ENSO and the Met Office three-month UK outlook; compare latest issue dates and probabilities independently. ENSO is a conditioning factor, not the cause of every weather event.
- **Independent seasonal experiment:** historical strong-SON ONI analogues against trailing climatology; estimate whole-season Wales and UK means and rain totals for DJF, JFM and MAM. Report chronological hindcast error, sample size, and an explicit skill gate. This is not a calibrated seasonal service.
- **Weather forecast layer:** GFS and GEFS via Open-Meteo for seven complete UTC days at Welsh locations and selected UK comparators. Track 850 hPa and 500 hPa temperature, 500 hPa heights, temperature at 2 m, pressure, land surface and shallow soil temperature, precipitation, fresh snow and modelled snow depth, freezing level, gusts and visibility. Do not condition daily model forecasts on ENSO a second time.

## First official comparison • 13 December 2026

- [NOAA CPC 10 December advisory](https://www.cpc.ncep.noaa.gov/products/analysis_monitoring/enso_advisory/ensodisc.shtml): strong-to-very-strong El Niño likely through Jan–Mar 2027 (greater than 81%), weakening through spring. November Niño-3.4 monthly value +2.3°C; distinct from historical SON ONI in the model.
- [Met Office 30 November outlook](https://www.metoffice.gov.uk/blog/2026/winter-outlook-what-an-increased-chance-of-cold-really-means): 40% of cold UK DJF category versus roughly 20% typical. The negative NAO signal increases potential for colder and drier weather, not continuous snow.
- [Met Office 2 December deep dive](https://www.metoffice.gov.uk/blog/2026/deep-dive-is-a-colder-winter-more-likely-this-year): ENSO, NAO and early stratospheric warming strengthen the cold signal. The simple 008 analogue does **not** capture those interacting physical drivers. Its first estimates disagree with the official direction and fail the minimum evidence gate. Prefer the official outlook.

This dated comparison is not automatically updated in this document. The weekly briefing checks current official sources; do not treat this snapshot as the current outlook after a new issue.

## Bannau Brycheiniog / Brecon Beacons

Pen y Fan is included as a summit proxy (886 m). **No go/no-go hiking advice from gridded forecasts.** For summit winds, exposure, severe chill, ice, clouds and hazards consult:

- [Met Office mountain forecast](https://weather.metoffice.gov.uk/specialist-forecasts/mountain/brecon-beacons)
- [Mountain Weather Information Service](https://www.mwis.org.uk/forecasts/english-and-welsh/brecon-beacons)
- [Met Office warnings](https://weather.metoffice.gov.uk/warnings-and-advice/uk-warnings)

Snowfall can accumulate or melt depending on precipitation type, wind, wet bulb/ground temperature, terrain and antecedent snow. Fresh snowfall ≠ lying snow depth. Mountain forecasts supersede the modelled point.

## Refresh locally

From the repository root:

```bash
python -m pip install -e ".[dev]"
pytest -q projects/008-el-nino-observatory/tests
python projects/008-el-nino-observatory/observatory.py --output /tmp/enso-008-new-run
python projects/008-el-nino-observatory/figures.py /tmp/enso-008-new-run
```

The output directory must not already exist. The proposed weekly GitHub Actions job retains unique timestamped run folders and publishes the latest successful report and charts only after tests and live fetches succeed. Once merged into the default branch, scheduling becomes eligible. Raw upstream responses are compressed losslessly and their uncompressed SHA-256 hashes are recorded in each report. Forecast API availability, usage terms and upstream data licensing apply. If a refresh fails, the previous dated publication remains and the job fails visibly.

## Next research stages

Pre-register tests for continuous ONI, relative ONI, EF/EP ENSO types, NAO/pressure patterns, polar vortex and sudden stratospheric warming; fit and compare regularized models against climatology, trend and persistence, then validate with independent archived forecasts and observations. Add gridded HadUK-Grid/ERA5 and Copernicus seasonal ensemble hindcasts for Wales area means, uncertainty calibration and spatial maps. Keep future snow forecasts limited to credible weather horizons; assimilate observations and score snowfall and snow depth separately.
