"""Hourly input and window rules shared by the SDK and operations screens."""

import numpy as np
import pandas as pd


def hourly_measure(frame: pd.DataFrame, primary: str, fallback: str) -> pd.Series:
    """Use one product per field. Preserve gaps in the selected series."""
    for name in (primary, fallback):
        if name in frame:
            values = pd.to_numeric(frame[name], errors="raise").astype(float)
            return values.where(np.isfinite(values))
    return pd.Series(np.nan, index=frame.index)


def rolling_hours(
    frame: pd.DataFrame, values: pd.Series, hours: int, *, crossings: bool = False
) -> pd.Series:
    """Sum observed hours in (t - window, t], preserving original row positions.

    Without timestamps the caller supplies consecutive hourly samples in order.
    Crossings require two adjacent, observed hours on the same asset.
    """
    if hours < 1:
        raise ValueError("Hourly window must be positive.")
    if hours == 1 and not crossings and "timestamp" not in frame:
        return values
    data = pd.DataFrame({"value": values.to_numpy(dtype=float)})
    data["site"] = frame["asset_id"].to_numpy() if "asset_id" in frame else 0
    if "timestamp" in frame:
        times = pd.to_datetime(frame["timestamp"], utc=True, format="mixed")
        if times.isna().any() or not times.eq(times.dt.floor("h")).all():
            raise ValueError("Hourly features require timestamps on the UTC hour.")
        data["time"] = times.array
        if data.duplicated(["site", "time"]).any():
            raise ValueError("Duplicate asset and UTC hour.")
        data = data.sort_values("time")
    result = np.full(len(data), np.nan)
    for _, group in data.groupby("site", sort=False):
        series = group["value"]
        if "time" in group:
            series = series.set_axis(pd.DatetimeIndex(group["time"]))
        if crossings:
            differences = series.diff().abs()
            if "time" in group:
                adjacent = group["time"].diff().eq(pd.Timedelta(hours=1))
                differences = differences.where(adjacent.to_numpy())
            series = differences.fillna(0).where(series.notna()) / 2
        window = f"{hours}h" if "time" in group else hours
        rolled = series.rolling(window, min_periods=1).sum().where(series.notna())
        result[group.index] = rolled.to_numpy()
    return pd.Series(result, index=frame.index)
