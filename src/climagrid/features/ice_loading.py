"""Weather screen for icing conditions, retained under its historical SDK name.

Precipitation phase, ice thickness and structural loads are unknown.
The temperature window, wind scaling and geometric mean are heuristics.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from climagrid.features.hourly import hourly_measure


class IceLoadingRisk:
    """
    Computes normalized ice loading risk for overhead T&D conductors.

    Parameters
    ----------
    temp_col:
        Temperature in °C.
    precip_col:
        Precipitation rate in mm/hr.
    wind_col:
        Wind speed in m/s.
    temp_ice_min_c:
        Lower temperature bound for ice accretion (default -10°C).
    temp_ice_max_c:
        Upper temperature bound for ice accretion (default +2°C).
    precip_threshold:
        Minimum precipitation rate (mm/hr) to trigger ice risk scoring.

    Example
    -------
    >>> ilr = IceLoadingRisk()
    >>> df = ilr.compute(env_df)
    >>> df["feat_ice_loading_risk"]
    """

    def __init__(
        self,
        temp_col: str = "hrrr_temperature_2m",
        precip_col: str = "hrrr_precipitation_rate",
        wind_col: str = "hrrr_wind_speed_10m",
        temp_ice_min_c: float = -10.0,
        temp_ice_max_c: float = 2.0,
        precip_threshold: float = 0.1,
    ):
        self._temp_col = temp_col
        self._precip_col = precip_col
        self._wind_col = wind_col
        self._temp_ice_min_c = temp_ice_min_c
        self._temp_ice_max_c = temp_ice_max_c
        self._precip_threshold = precip_threshold

    def compute(self, df: pd.DataFrame) -> pd.DataFrame:
        """Add feat_ice_loading_risk column [0, 1]. Returns a copy."""
        df = df.copy()

        if not self._temp_ice_min_c < 0 < self._temp_ice_max_c or self._precip_threshold < 0:
            raise ValueError("Check the icing temperature window and precipitation threshold.")
        temp = hourly_measure(df, self._temp_col, "nasa_temperature_2m")
        precip = hourly_measure(df, self._precip_col, "nasa_precipitation")
        wind = hourly_measure(df, self._wind_col, "nasa_wind_speed_10m")
        inside = temp.between(self._temp_ice_min_c, self._temp_ice_max_c)
        span = max(abs(self._temp_ice_min_c), abs(self._temp_ice_max_c))
        temperature = (1 - temp.abs() / span).where(inside, 0)
        wet = (precip / 10).clip(0, 1).where(precip >= self._precip_threshold, 0)
        valid = temp.notna() & (wind >= 0) & (precip >= 0)
        df["feat_ice_loading_risk"] = np.cbrt((temperature * wet * (wind / 20).clip(0, 1)).where(valid))
        return df
