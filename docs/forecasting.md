# Forecasting

The optional Python model forecasts daily environmental features. Typical inputs are recent site history, calendar terms and location. Its default seven-day horizon describes the time from the last usable observation day. Check each forecast origin against the decision time. Publication delays can consume much of that lead.

The [dashboard](operations.md) separately screens supplied future weather or repeats the latest score. Its demonstration uses a synthetic scenario. Neither the dashboard outlook nor the statistical model predicts equipment failures. See the [public backtest](validation_notes.md).

## Install

Forecasting needs the optional `[ml]` extra (LightGBM, scikit-learn, pyarrow):

```bash
pip install "climagrid[ml]"
```

## Quick start

`climagrid.forecast` is **load-and-serve**: it loads models you trained earlier and serves a forecast. It does not train. Train and save models first (see [Saving and reusing a trained model](#saving-and-reusing-a-trained-model) or the `examples/kaggle_training.ipynb` notebook), then:

```python
import climagrid

forecast = climagrid.forecast(
    "my_assets.csv",   # asset_id, lat, lon
    "models/",         # dir with manifest.json + saved models, or a single .joblib
)
print(forecast.head())
```

**Load only trusted models.** A joblib file can execute arbitrary code. Keep the manifest and all model files in a protected directory. The default request ends on the previous UTC day. Late or incomplete data may leave an older forecast origin or omit a site.

The result is long form, one row per `(asset_id, origin_date, target, horizon_day)`:

| Column | Meaning |
|---|---|
| `asset_id` | Asset identifier |
| `origin_date` | The day the forecast is issued from |
| `forecast_date` | `origin_date + horizon_day` |
| `horizon_day` | Lead time in days (1..H) |
| `target` | Stress feature being forecast |
| `p10` / `p50` / `p90` | 10th / 50th / 90th percentile forecast |
| `served_model` | `lightgbm` or `persistence` (see below) |

`p50` is the point forecast; `p10`-`p90` is a nominal 80% prediction interval. The quantiles are guaranteed non-decreasing (`p10 <= p50 <= p90`).

When serving from a `manifest.json`, a factor whose `recommendation` is `baseline` (the trained model did not beat persistence by enough on active periods in the backtest) is served by the persistence baseline: `p50` is the latest observed value, and `p10`/`p90` are NaN because persistence has no fitted interval at serve time. Pass `use_recommendation=False` to always serve the saved LightGBM model.

## Configuration (training)

`ForecastConfig` controls how a model is **trained** (targets, horizon, history, quantiles, calibration). You pass it when fitting a model; `forecast` reads the config back from the saved model, so you do not pass it at serve time.

```python
from climagrid import ForecastConfig

config = ForecastConfig(
    targets=["feat_thermal_aging_factor"],  # which stress features to forecast
    horizon_days=7,                         # forecast up to 7 days ahead
    history_years=15,                       # default training history length
    quantiles=[0.1, 0.5, 0.9],              # prediction-interval quantiles
    calibrate_intervals=True,               # conformal interval calibration
)
```

The default target is `feat_thermal_aging_factor`, a per-row Arrhenius function of temperature with a fixed assumed temperature rise. Forecasting more targets trains more models (one per target, horizon, and quantile).

## How it works

1. **Panel build** ([`build_training_panel`](api/forecast.md)): fetches hourly climagrid features per asset (streaming one asset at a time to bound memory) and aggregates them to one value per UTC day (default daily maximum). A daily value requires 24 valid hourly target samples.
2. **Supervised frame** ([`build_supervised_frame`](api/forecast.md)): builds strictly backward-looking predictors, autoregressive lags, trailing rolling mean/std, day-of-year harmonics and static location, plus the shifted target columns `y_h1..y_hH`.
3. **Model**: one LightGBM quantile regressor per `(horizon, quantile)` using the direct multi-horizon strategy. Training pools assets. The `per_asset` flag controls the climatology baseline. Generalization to unseen sites requires a separate test.
4. **Forecast**: predicts forward from each asset's most recent day.

Calendar alignment assumes the origin measurement is already available. For revised source products, reconstruct data availability separately. Within the panel, rows are sorted by `(asset_id, date)` first, lags look only backward, and rolling windows exclude the origin day.

## Baselines and backtesting

Compare on common out-of-sample rows.

- **Persistence**: tomorrow looks like today.
- **Climatology**: the historical day-of-year average.

`evaluate` runs a rolling-origin backtest with an embargo of at least the maximum horizon. The last training label precedes the first test origin. Test predictors may include earlier training observations. The metrics use common finite values for all methods. Check `n`, `n_excluded` and any missing folds before interpreting them.

```python
from climagrid.forecasting import evaluate
from climagrid.forecasting.dataset import build_training_panel

panel = build_training_panel("my_assets.csv", start, end, config)
scores = evaluate(panel, config, n_splits=3, test_size_days=90)
print(scores[["target", "horizon_day", "skill_vs_persistence", "interval_coverage"]])
```

`skill_vs_persistence = 1 - MSE_model / MSE_persistence`: positive means the model beats persistence, zero means it ties, negative means it loses. Check each lead and test period separately. For sparse targets, inspect both missed events and false positives. Event-only scores omit false positives.

### How much history to use

More history strengthens the seasonal signal but the oldest years reflect a slightly different climate. Rather than guess, `history_ablation` measures it:

```python
from climagrid.forecasting.backtest import history_ablation

ablation = history_ablation(panel, config, windows_years=[10, 15, 25])
```

Choose a history length on validation periods and reserve a later, untouched period for the final test.

## Calibrated prediction intervals

Setting `calibrate_intervals=True` holds out recent data to estimate how far the outer quantiles should widen. Dependence and drift can prevent nominal coverage. Measure performance separately by lead and season.

```python
config = ForecastConfig(
    calibrate_intervals=True,
    calibration_method="mondrian",  # "constant" | "normalized" | "mondrian"
    calibration_days=365,           # hold out a full year, see note below
)
# set this on the config you train the model with; it is saved with the model.
model = LightGBMForecaster(config).fit(supervised_frame, target)
```

With `calibrate_intervals=True`, `fit()` holds out the most recent `calibration_days` as the calibration set, fits on the days before it (leaving an embargo gap of `effective_embargo_days`), and applies `calibration_method`. If the data is too short to hold out a calibration window, it logs a warning and fits without calibration. `fit(..., calibrate=False)` turns this off for one call. You can also call `model.calibrate(calibration_frame, target)` yourself; without a `method` argument it uses `config.calibration_method`.

The model sorts quantiles consistently at calibration and inference. Adjustments can only widen the interval. The constant method uses one additive adjustment per lead. The normalized method scales by a local width with a positive floor. The Mondrian method groups forecast dates by meteorological season and falls back to a pooled adjustment for groups with fewer than 50 examples. Cover a full seasonal cycle when possible. Holding data out for calibration changes the training set and can change the fitted median.

## Where to run it

A CPU is sufficient for the bundled replay. Resource use scales with sites, dates and model count. Use an approved environment for any private records. Protect the cached panel, which includes identifiers and locations, and refresh it after data corrections.

## Saving and reusing a trained model

`forecast` only serves; training is a separate, explicit step. Train once on long history, save the model, then serve it cheaply:

```python
from datetime import datetime, timezone

from climagrid import forecast
from climagrid.forecasting import ForecastConfig
from climagrid.forecasting.dataset import build_supervised_frame, build_training_panel
from climagrid.forecasting.models import LightGBMForecaster

config = ForecastConfig()
start = datetime(2015, 1, 1, tzinfo=timezone.utc)
end = datetime(2024, 12, 31, tzinfo=timezone.utc)
panel = build_training_panel("my_assets.csv", start, end, config)
target = config.targets[0]
model = LightGBMForecaster(config).fit(
    build_supervised_frame(panel, target, config), target
)
model.save("thermal_model.joblib")

# later, anywhere - load-and-serve, no retraining:
forecast_df = forecast("my_assets.csv", "thermal_model.joblib")
```

Default lags and rolling terms reach back 30 days. Serving requests another 15 days and the panel builder fetches 35 days of warm-up history for rolling features. Incomplete periods and provider latency can reduce the number of usable days.

The Kaggle training notebook (`examples/kaggle_training.ipynb`) puts this together end to end: it fetches the full history once (cached), trains on 10-year, 15-year and full-record windows, backtests all three on the same recent period to pick the most accurate, and saves every model for download.

## Command line

```bash
# Serve a forecast from saved models (a directory with manifest.json, or one .joblib)
climagrid forecast --assets my_assets.csv --model-dir models/ -o forecast.parquet
```

Backtesting (rolling-origin skill scores) is done programmatically with `climagrid.forecasting.evaluate` or in the training notebook, not via the CLI.
