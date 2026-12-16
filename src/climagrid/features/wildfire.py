"""
WildfireProximityScore: normalized wildfire risk for T&D infrastructure.

Wildfire is the fastest-growing cause of major U.S. transmission and
distribution outages. Key risk pathways:
- Direct flame contact with conductors (phase-to-phase faults)
- Smoke particles reducing air insulation strength (flashovers)
- Pole and structure ignition
- Post-fire debris flow and slope instability damaging underground lines

The score combines:
1. Distance to the nearest fire perimeter boundary (from USFS WFIGS)
2. Optionally: NOAA HRRR-derived fire weather index (temperature, humidity, wind)
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd

from climagrid.sources.usfs_wfigs import compute_proximity

# Distance decay: risk drops to ~5% at this distance (km)
_HALF_DISTANCE_KM = 10.0


class WildfireProximityScore:
    """
    Computes a normalized wildfire proximity score [0, 1] for asset locations.

    Parameters
    ----------
    max_risk_distance_km:
        Distance within which risk = 1.0 (fire perimeter adjacent). Default 1 km.
    zero_risk_distance_km:
        Distance beyond which risk ≈ 0. Default 200 km.
    use_fire_weather:
        If True and fire weather columns are present, modulate score by
        fire weather conditions (temperature, humidity, wind).
    temp_col:
        Temperature column for fire weather modulation.
    rh_col:
        Relative humidity column.
    wind_col:
        Wind speed column.

    Example
    -------
    >>> wfigs = WfigsAdapter()
    >>> fires_df = wfigs.fetch(bbox, start_dt, end_dt)
    >>> score = WildfireProximityScore()
    >>> df = score.compute(asset_df, fires_df)
    >>> df["feat_wildfire_proximity"]
    """

    def __init__(
        self,
        max_risk_distance_km: float = 1.0,
        zero_risk_distance_km: float = 200.0,
        use_fire_weather: bool = True,
        temp_col: str = "hrrr_temperature_2m",
        rh_col: str = "hrrr_relative_humidity_2m",
        wind_col: str = "hrrr_wind_speed_10m",
    ):
        self._max_risk_km = max_risk_distance_km
        self._zero_risk_km = zero_risk_distance_km
        self._use_fire_weather = use_fire_weather
        self._temp_col = temp_col
        self._rh_col = rh_col
        self._wind_col = wind_col

    def compute(self, df: pd.DataFrame, fires_df: pd.DataFrame | None) -> pd.DataFrame:
        """
        Add feat_wildfire_proximity column to df.

        Parameters
        ----------
        df:
            Asset-level environmental DataFrame with lat/lon columns.
        fires_df:
            DataFrame returned by WfigsAdapter.fetch() with fire perimeter data.
            An empty DataFrame means fire data was fetched and no fires were
            found, which gives a score of 0. ``None`` means fire data is not
            available (not requested, or the fetch failed); the score is then
            NaN, because missing data is not evidence of low risk.

        Returns
        -------
        pd.DataFrame
            Input df with feat_wildfire_proximity [0,1] and
            wfigs_nearest_fire_km, wfigs_fire_active, wfigs_fire_area_ha added.
        """
        df = df.copy()

        if fires_df is None or "lat" not in df.columns:
            df["feat_wildfire_proximity"] = float("nan")
            df["wfigs_nearest_fire_km"] = float("nan")
            df["wfigs_fire_active"] = pd.array([pd.NA] * len(df), dtype="boolean")
            df["wfigs_fire_area_ha"] = float("nan")
            return df

        if fires_df.empty:
            df["feat_wildfire_proximity"] = 0.0
            df["wfigs_nearest_fire_km"] = float("inf")
            df["wfigs_fire_active"] = False
            df["wfigs_fire_area_ha"] = 0.0
            return df

        # Only apply a discovered fire to the interval before containment.
        # Perimeters may reflect later revisions, so these remain retrospective.
        timed = "timestamp" in df and "fire_discovery_dt" in fires_df
        if timed:
            discovery = pd.to_datetime(fires_df["fire_discovery_dt"], utc=True)
            containment = pd.to_datetime(fires_df.get("fire_contained_dt", pd.Series(pd.NaT, index=fires_df.index)), utc=True)
            if discovery.isna().any():
                return self.compute(df, None)
            changes = pd.DatetimeIndex(pd.concat([discovery, containment]).dropna().unique()).sort_values()
            epochs = changes.searchsorted(pd.to_datetime(df["timestamp"], utc=True), side="right")
            active_sets = {}
            for epoch in np.unique(epochs):
                if epoch == 0:
                    active_sets[epoch] = fires_df.iloc[:0]
                    continue
                at = changes[epoch - 1]
                active_sets[epoch] = fires_df.loc[(discovery <= at) & (containment.isna() | (containment > at))].assign(fire_active=True)
        else:
            epochs = np.zeros(len(df), dtype=int)
            active_sets = {0: fires_df}
        # For each unique asset location and fire set, compute proximity
        location_cache: dict[tuple, tuple[float, bool, float]] = {}
        proximities = []
        for lat, lon, epoch in zip(df["lat"], df["lon"], epochs, strict=True):
            key = (lat, lon, epoch)
            if key not in location_cache:
                location_cache[key] = compute_proximity(lat, lon, active_sets[epoch])
            proximities.append(location_cache[key])
        df["wfigs_nearest_fire_km"] = [p[0] for p in proximities]
        df["wfigs_fire_active"] = [p[1] for p in proximities]
        df["wfigs_fire_area_ha"] = [p[2] for p in proximities]

        # Distance-based score: exponential decay
        dist = df["wfigs_nearest_fire_km"]
        base_score = np.where(
            dist <= self._max_risk_km,
            1.0,
            np.exp(
                -math.log(20) * (dist - self._max_risk_km)
                / (self._zero_risk_km - self._max_risk_km)
            ),
        )
        base_score = np.clip(base_score, 0.0, 1.0)

        # Fire weather modulation (optional)
        if self._use_fire_weather:
            weather_factor = self._fire_weather_factor(df)
            base_score = np.clip(base_score * weather_factor, 0.0, 1.0)

        df["feat_wildfire_proximity"] = base_score
        return df

    def _fire_weather_factor(self, df: pd.DataFrame) -> np.ndarray:
        """
        Return a multiplicative modulation factor [0.5, 2.0] based on
        fire weather conditions. Values > 1 amplify risk under extreme
        conditions; values < 1 reduce risk under benign conditions.
        """
        factor = np.ones(len(df))

        # High temperature increases risk
        if self._temp_col in df.columns:
            temp = df[self._temp_col].fillna(20.0)
            factor *= np.clip(1.0 + (temp - 20.0) / 40.0, 0.5, 2.0)

        # Low humidity increases risk
        if self._rh_col in df.columns:
            rh = df[self._rh_col].fillna(50.0)
            factor *= np.clip(2.0 - rh / 50.0, 0.5, 2.0)

        # High wind increases risk
        if self._wind_col in df.columns:
            wind = df[self._wind_col].fillna(0.0)
            factor *= np.clip(1.0 + wind / 20.0, 0.5, 2.0)

        return np.clip(factor, 0.5, 2.0)
