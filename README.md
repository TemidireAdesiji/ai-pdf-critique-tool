<p align="center">
  <img src="https://raw.githubusercontent.com/TemidireAdesiji/climagrid/main/docs/assets/banner.png" alt="climagrid" />
</p>

<h1 align="center">climagrid</h1>

<p align="center">
  <strong>Screen environmental exposure across your electric utility’s equipment register.</strong><br>
  ClimaGrid is an Apache 2.0 dashboard and Python toolkit for utility engineers, maintenance planners and researchers.
</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-Apache%202.0-blue.svg" alt="License: Apache 2.0" /></a>
  <a href="https://pypi.org/project/climagrid/"><img src="https://img.shields.io/pypi/v/climagrid?logo=pypi&logoColor=white&cacheSeconds=1" alt="PyPI" /></a>
  <a href="https://github.com/TemidireAdesiji/climagrid/actions/workflows/ci.yml"><img src="https://github.com/TemidireAdesiji/climagrid/actions/workflows/ci.yml/badge.svg" alt="CI" /></a>
  <a href="https://climagrid.readthedocs.io/en/latest/"><img src="https://readthedocs.org/projects/climagrid/badge/?version=latest" alt="Docs" /></a>
  <img src="https://img.shields.io/badge/python-3.10+-3776ab?logo=python&logoColor=white" alt="Python 3.10+" />
  <a href="https://doi.org/10.5281/zenodo.20256535"><img src="https://img.shields.io/badge/DOI-10.5281%2Fzenodo.20256535-blue.svg" alt="DOI" /></a>
  <a href="https://codecov.io/github/TemidireAdesiji/climagrid"><img src="https://codecov.io/github/TemidireAdesiji/climagrid/graph/badge.svg?token=ACX1C8SW1Q" alt="Coverage" /></a>
</p>

---

## Operations dashboard

A maintenance planner can open ClimaGrid in a browser, review the territory map, inspect the evidence for an asset and prepare a field brief. The offline demonstration models a representative utility network in central Washington with 48 assets, 30 days of hourly weather and a seven-day outlook. The data are synthetic and do not represent actual utility infrastructure or operational records.

For a utility pilot, import the equipment register, load public NASA POWER history or upload local measurements, and record inspections under the utility’s own asset IDs. The packaged dashboard runs on a trusted workstation. [Start the operations dashboard](docs/operations.md)

[![ClimaGrid dashboard showing the synthetic Cascade Electric territory, ranked inspection priorities and stress outlook](docs/assets/operations-overview.png)](docs/operations.md)

## Evaluate ClimaGrid

See the [public deployment guide](docs/public_demo.md) for the isolated demo image and its security limits. Use only synthetic data on a public service.

Start with **Methodology → Verify the calculations**. Six synthetic cases include hand calculations, missing observations and text IDs with leading zeros. Download the kit and compare the results in your GIS or with `climagrid screen`. A separate public-weather experiment tests the optional forecast model against simple baselines.

- [Independent evaluation and GIS exchange](docs/evaluation.md) covers file-based workflows alongside existing systems, including considerations for NISC and Esri users.
- [Engineering audit](docs/engineering_audit.md) describes the equations, data-quality checks, changes to earlier results and open questions.
- [Validation notes](docs/validation_notes.md) include reproducible forecast results and limitations.

Use the branch build for this evaluation. The PyPI badge and published documentation describe released software.

## What it does

climagrid pulls from five open-source federal data sources, joins the data to your asset locations, and computes grid stress features ready to drop into any model or spreadsheet. One call in, one DataFrame out.

The optional [forecasting module](docs/forecasting.md) estimates future daily feature values. Interval calibration is optional. Always check observed coverage and forecast origin dates.

![climagrid pipeline](https://raw.githubusercontent.com/TemidireAdesiji/climagrid/main/docs/assets/pipeline.png)

---

## Who this is for

- **Rural electric cooperatives** and **municipal utilities** that want to start using weather and environmental data in their maintenance planning but don't have a data-science team to build the pipeline.
- **Utility engineers** who already run predictive-maintenance or anomaly-detection models and want to add environmental stress features to them as additional inputs.
- **Researchers and journalists** studying grid resilience and rural energy equity.

---

## Quick start

For the Python API, install the core package:

```bash
pip install climagrid
```

```python
import climagrid
from datetime import datetime, timezone

df = climagrid.run(
    "my_transformers.csv",          # CSV with asset_id, lat, lon columns
    start_dt=datetime(2024, 7, 1,  tzinfo=timezone.utc),
    end_dt=datetime(2024, 7, 31, 23, tzinfo=timezone.utc),
    sources=["nasa_power"],         # no API key required
    features="all",
)
df.to_parquet("stress_features.parquet")
```

![climagrid terminal demo](https://raw.githubusercontent.com/TemidireAdesiji/climagrid/main/docs/assets/demo.gif)

You now have a file you can join to your maintenance records and feed into whatever model or spreadsheet you already use. See the [quickstart notebook](https://github.com/TemidireAdesiji/climagrid/blob/main/examples/quickstart.ipynb) for a worked example.

Prefer a ready-to-read deliverable over a DataFrame? One command turns an asset list into a ranked inspection report (PDF) and an inspection-list CSV, no Python required:

```bash
pip install "climagrid[report]"
climagrid report --assets my_assets.csv --start 2024-07-01 --end 2024-07-31
```

The original report ranks each site by its highest within-feature percentile of period peaks. This relative rank depends on the comparison group. For the dashboard’s daily screening policy use `climagrid screen`. Both methods screen exposure and require separate evidence about actual equipment condition.

![Asset thermal stress map, 33 real substations across 7 U.S. states](https://raw.githubusercontent.com/TemidireAdesiji/climagrid/main/docs/assets/quickstart_map.png)

For the lower-level adapter API (fetching individual data sources, custom feature computation) see the [documentation](https://climagrid.readthedocs.io).

---

## Forecasting

The Python model estimates future environmental features. The operations dashboard provides a persistence baseline and can screen an uploaded weather outlook. These methods answer different questions.

```bash
pip install "climagrid[ml]"
```

```python
import climagrid

# Train models once (see the forecasting guide / training notebook), then serve:
forecast = climagrid.forecast(
    "my_assets.csv",   # asset_id, lat, lon
    "models/",         # saved models: a dir with manifest.json, or a single .joblib
)
# → per-asset, per-horizon p10 / p50 / p90 stress forecasts
```

In a [three-location public benchmark](docs/validation_notes.md), average skill for the temperature-based proxy was positive at all seven leads. The model lost to persistence at short leads in one test window and its nominal 80% interval covered about 74% at day seven.

---

## Data sources

| Agency | Dataset | Variables | Frequency |
|---|---|---|---|
| NOAA | HRRR (3 km CONUS) | Temperature, wind, precipitation, humidity, solar | Hourly |
| NOAA | NCEI CDO (GHCND) | Temperature, wind, precipitation | Daily |
| NASA | POWER API (MERRA-2) | Surface meteorology, irradiance | Hourly |
| USDA NRCS | SCAN / SNOTEL | Soil moisture, soil temperature, snow water equivalent | Hourly |
| USFS / NIFC | WFIGS | Active wildfire perimeters, fire area | Daily |

All sources are free and publicly accessible. NOAA NCEI requires a free API token (register at ncdc.noaa.gov/cdo-web/token, then set the `NOAA_CDO_TOKEN` environment variable). All other sources work without credentials.

---

## Environmental stress features

| Feature | Output column | Example assets | Basis |
|---|---|---|---|
| Transformer aging sensitivity | `feat_thermal_aging_factor` | Transformers | Arrhenius model with assumed rise |
| Heat accumulation hours | `feat_heat_hours_above_35c` | Transformers, switchgear | Temperature threshold |
| Freeze-thaw cycles | `feat_freeze_thaw_cycles` | Conductors, insulators, poles | n/a |
| Icing conditions | `feat_ice_loading_risk` | Overhead T&D lines | Weather heuristic |
| Soil moisture proxy | `feat_soil_saturation_index` | Underground cables, poles | n/a |
| Wildfire proximity score | `feat_wildfire_proximity` | All overhead assets | n/a |
| Line heating proxy | `feat_conductor_sag_index` | Overhead T&D lines | Weather-only proxy |

---

## How this is different from existing tools

| Tool | What it does | How climagrid is different |
|---|---|---|
| atlite (PyPSA) | Turns weather into renewable-generation forecasts | climagrid focuses on environmental stress on equipment, not generation |
| ERAD (NREL) | Estimates damage from one-time disasters (hurricanes, floods) | climagrid produces continuous stress features for day-to-day maintenance |
| OpenSTEF | Forecasts feeder load using weather inputs | climagrid produces environmental stress features, not load forecasts |
| NRECA OMF | Simulates rural-coop feeders to evaluate new technologies | climagrid feeds maintenance models, not feeder simulators |
| EEweather (OpenDSM) | Pulls NOAA temperature for energy-efficiency baselines | climagrid integrates five federal sources and produces grid-stress features |

See the [full related-work review](https://github.com/TemidireAdesiji/climagrid/blob/main/docs/related_work.md).

---

## Evaluating impact

A utility can measure review time, data quality and field findings in a local trial. Benefits and costs depend on that evidence. See the [pilot measurement guide](docs/national_impact.md).

## Citation

If you use climagrid in research, regulatory filings, or utility planning, please cite it using the metadata in [CITATION.cff](https://github.com/TemidireAdesiji/climagrid/blob/main/CITATION.cff), or:

```
Adesiji, T. (2026). climagrid: Open-source environmental stress feature toolkit
to support electric utility predictive maintenance (v0.3.0). Apache 2.0.
https://doi.org/10.5281/zenodo.20256535
```

---

## Contributing

climagrid welcomes contributions from utility engineers, data scientists, and researchers. See [CONTRIBUTING.md](https://github.com/TemidireAdesiji/climagrid/blob/main/CONTRIBUTING.md) for how to add a new data source adapter or stress feature. Project governance is documented in [GOVERNANCE.md](https://github.com/TemidireAdesiji/climagrid/blob/main/GOVERNANCE.md).

---

## License

Apache License 2.0. See [LICENSE](https://github.com/TemidireAdesiji/climagrid/blob/main/LICENSE) for full text.

Copyright 2026 Temidire Adesiji
