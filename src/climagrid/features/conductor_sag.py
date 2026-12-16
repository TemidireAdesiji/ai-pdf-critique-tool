"""Overhead-line heating proxy retained under its historical SDK name.

The weather-only approximation omits load, radiation, span geometry and
mechanical tension. It cannot determine sag, clearance or an IEEE 738 rating.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from climagrid.features.hourly import hourly_measure


class ConductorSagIndex:
    """
    Calculate a dimensionless heating proxy from concurrent hourly inputs.
    Default scaling uses 25 to 75 °C as reference points. Diameter cancels
    between the simplified heating and cooling terms. Emissivity is retained
    for API compatibility and has no effect.

    Parameters
    ----------
    temp_col:
        Ambient temperature column in °C.
    solar_col:
        Global horizontal irradiance column in W/m².
    wind_col:
        Wind speed column in m/s. Wind is the primary cooling mechanism.
    max_sag_temp_c:
        Upper proxy scaling reference in °C. Default 75°C.
    conductor_absorptivity:
        Solar absorptivity of the conductor surface (0-1). Default 0.5.
    conductor_emissivity:
        Emissivity for radiated cooling (0-1). Default 0.5.
    conductor_diameter_mm:
        Conductor outer diameter for convective heat loss. Default 28.1 mm (Drake ACSR).

    Example
    -------
    >>> csi = ConductorSagIndex()
    >>> df = csi.compute(env_df)
    >>> df["feat_conductor_sag_index"]
    """


    def __init__(
        self,
        temp_col: str = "hrrr_temperature_2m",
        solar_col: str = "hrrr_solar_irradiance_ghi",
        wind_col: str = "hrrr_wind_speed_10m",
        max_sag_temp_c: float = 75.0,
        conductor_absorptivity: float = 0.5,
        conductor_emissivity: float = 0.5,
        conductor_diameter_mm: float = 28.1,
    ):
        self._temp_col = temp_col
        self._solar_col = solar_col
        self._wind_col = wind_col
        self._max_sag_temp_c = max_sag_temp_c
        self._alpha = conductor_absorptivity
        self._eps = conductor_emissivity
        self._d = conductor_diameter_mm / 1000.0  # convert to metres

    def compute(self, df: pd.DataFrame) -> pd.DataFrame:
        """Add feat_conductor_sag_index column [0, 1]. Returns a copy."""
        df = df.copy()

        if not self._max_sag_temp_c > 25 or not 0 <= self._alpha <= 1 or not self._d > 0:
            raise ValueError("Check the heating reference, absorptivity and diameter.")
        temp = hourly_measure(df, self._temp_col, "nasa_temperature_2m")
        solar = hourly_measure(df, self._solar_col, "nasa_solar_irradiance_ghi")
        wind = hourly_measure(df, self._wind_col, "nasa_wind_speed_10m")
        rise = self._alpha * solar / (10 * np.sqrt(wind.clip(lower=0.5)))
        proxy = (temp + rise - 25) / (self._max_sag_temp_c - 25)
        df["feat_conductor_sag_index"] = proxy.clip(0, 1).where((solar >= 0) & (wind >= 0))
        return df
