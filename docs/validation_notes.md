# Validation Notes

## What the tests establish

The [six reference cases](evaluation.md) check arithmetic, input completeness and interoperability on synthetic records. They do not establish physically valid equipment temperatures, clearances, ice thickness, failure probabilities or inspection thresholds. See the [engineering audit](engineering_audit.md) for the scope of each feature.

## Historical outage exploration

Earlier project work compared environmental indicators with ORNL EAGLE-I county-level counts of customers without power. The following findings are historical reports. This audit did not reproduce the original analysis or verify its effect sizes.

- For Winter Storm Uri (Texas, February 2021), per-customer outage severity correlated with the ice-loading feature (a roughly 3.75x lift from the lowest to highest stress quintile).
- That relationship did not replicate elsewhere. For the June 2021 Pacific Northwest heat dome, the thermal-aging feature showed no positive relationship to outage severity (Washington was strongly negative).
- In a daily outage-occurrence model, adding climagrid features to raw weather produced essentially no predictive lift (within noise across Texas, Washington, Oregon, and California).

Population, demand, storms and operator load shedding can all influence county outage measures. They cannot identify the condition of an individual asset.

## What validation would require

A failure study would require time-stamped asset histories, failures, comparable non-failures, exposure time, load, maintenance and censoring information. A utility could first test a narrower question about inspection findings at a fixed review capacity. See [evaluating utility impact](national_impact.md).

## Public forecast replay

This benchmark uses hourly air temperature from the [NASA Langley Research Center POWER Project](https://power.larc.nasa.gov/docs/services/api/temporal/hourly/). The three illustrative grid points are in Washington (47.45, −120.30), Texas (31.55, −97.15) and Minnesota (45.00, −93.25). No equipment data are used. The stored input comprises 5,481 UTC site-days from 2020 through 2024. Each has 24 valid samples. The target is the daily maximum of the Arrhenius proxy with a fixed 25 °C rise. It increases monotonically with temperature, so applying it to the daily maximum gives the same peak.

The pooled LightGBM model uses observed target history, location and calendar terms. It has 80 trees per lead and quantile, one training thread, no interval calibration and no weather forecast inputs. Four expanding training windows precede consecutive 91-day test blocks of forecast origins from January 3 through December 31, 2024. Training origins are separated from test origins by a seven-day embargo. For each forecast date, persistence uses the value at the origin and climatology uses historical day-of-year means by site. A missing climatology key falls back to the overall training mean.

Skill is `1 − MSE(p50) / MSE(baseline)`. Positive values favor the fitted median. The table averages metrics equally across the four blocks. The counts sum paired comparisons. Future targets beyond the input period are unavailable and excluded.

| Days ahead | Paired observations | Skill vs persistence | Skill vs climatology | Observed p10–p90 coverage |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 1,089 | 0.075 | 0.712 | 82.5% |
| 2 | 1,086 | 0.153 | 0.588 | 78.8% |
| 3 | 1,083 | 0.201 | 0.462 | 76.5% |
| 4 | 1,080 | 0.255 | 0.403 | 75.6% |
| 5 | 1,077 | 0.257 | 0.341 | 74.9% |
| 6 | 1,074 | 0.275 | 0.333 | 75.1% |
| 7 | 1,071 | 0.271 | 0.304 | 73.9% |

**Averages hide weaker periods.** From July 3 through October 1 the model lost to persistence at one and two days (skill −0.061 and −0.060). At day seven that block covered only 65.9% of outcomes within the nominal 80% interval.

This is one test year at three previously seen locations. Repeated dates and sites create dependence. No confidence intervals or geographic holdouts are provided. Revised historical data can differ from the inputs available at forecast time. The experiment cannot establish real-world lead time, performance on other targets or locations, or field benefits. Earlier project summaries of a 33-site notebook exercise used a different protocol and remain unverified in this audit.

## Reproduce the results

Use this branch with the `ml` extra. From the repository root, the second command below works offline after installation.

```bash
python -m pip install ".[ml]"
python examples/evaluate_public_weather.py --output replay
```

Compare `replay/folds.csv` and `replay/run.json` with `examples/data/public_backtest.csv` and `examples/data/public_backtest.json`. The manifest records the configuration, input hash and package versions. The supplied input is `examples/data/public_temperature.csv`. The audit replay matched all 28 result rows byte for byte on the recorded environment. Other builds can produce small numerical differences. Pass `--fetch --output refreshed` to obtain an independent snapshot from NASA. This sends the three public coordinates and dates to NASA. Check for changes to the input hash before attributing a discrepancy to the model.
