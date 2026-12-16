"""Reproduce a small, fixed historical benchmark using public grid points.

Run with the ml extra. The bundled CSV is sufficient for an offline replay.
Use --fetch to create a fresh input snapshot in a separate output directory.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path

import pandas as pd

from climagrid.features import ThermalStressIndex
from climagrid.forecasting import ForecastConfig, evaluate
from climagrid.sources.nasa_power import NasaPowerAdapter

SITES = {"WA": (47.45, -120.30), "TX": (31.55, -97.15), "MN": (45.0, -93.25)}
TARGET = "feat_thermal_aging_factor"
INPUT = Path(__file__).parent / "data" / "public_temperature.csv"


def fetch_temperatures() -> pd.DataFrame:
    adapter = NasaPowerAdapter(timeout=90)
    frames = []
    for site, (lat, lon) in SITES.items():
        print("Fetching public grid point", site, flush=True)
        weather = adapter.fetch_point(
            lat,
            lon,
            datetime(2020, 1, 1, tzinfo=timezone.utc),
            datetime(2024, 12, 31, 23, tzinfo=timezone.utc),
        )
        if weather.timestamp.duplicated().any():
            raise ValueError("Duplicate provider hours")
        daily = (
            weather.set_index("timestamp")["nasa_temperature_2m"]
            .resample("D")
            .agg(["max", "count"])
        )
        daily.index.name = "date"
        daily.index = daily.index.tz_localize(None)
        frames.append(daily.reset_index().assign(asset_id=site, lat=lat, lon=lon))
    return pd.concat(frames, ignore_index=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch", action="store_true")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(exist_ok=True, parents=True)
    path = INPUT
    if args.fetch:
        path = args.output / INPUT.name
        fetch_temperatures().to_csv(path, index=False)
    data = pd.read_csv(path, parse_dates=["date"])
    calendar = pd.date_range("2020-01-01", "2024-12-31")
    for site in SITES:
        if not pd.DatetimeIndex(data.loc[data.asset_id == site, "date"]).equals(
            calendar
        ):
            raise ValueError(f"Check date coverage for {site}")
    # FAA is monotone in temperature for a fixed hotspot rise.
    data["nasa_temperature_2m"] = data["max"].where(data["count"].eq(24))
    panel = ThermalStressIndex().compute(data)
    config = ForecastConfig(
        n_estimators=80, n_jobs=1, per_asset=True, calibrate_intervals=False
    )
    result = evaluate(panel, config, n_splits=4, test_size_days=91)
    result.to_csv(args.output / "folds.csv", index=False)
    metadata = {
        "input_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "incomplete_days": int(data["count"].ne(24).sum()),
        "packages": {
            k: version(k)
            for k in ("numpy", "pandas", "lightgbm", "scikit-learn", "climagrid")
        },
        "config": config.model_dump(mode="json"),
    }
    (args.output / "run.json").write_text(json.dumps(metadata, indent=2) + "\n")
    print(metadata["input_sha256"], metadata["incomplete_days"])
    print(
        result.groupby("horizon_day")[
            ["skill_vs_persistence", "skill_vs_climatology", "interval_coverage"]
        ].mean()
    )
    print(result.groupby("horizon_day")["n"].sum())


if __name__ == "__main__":
    main()
