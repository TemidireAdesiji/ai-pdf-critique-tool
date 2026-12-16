"""
ThermalStressIndex: transformer thermal aging and heat stress features.

Uses the aging relationship associated with IEEE C57.91-2011 (Guide for Loading
Mineral-Oil-Immersed Transformers):

1. Functional Aging Acceleration factor (FAA): the Arrhenius-based ratio
   of the insulation aging rate at assumed hotspot temperature vs. the reference
   (110°C hotspot for normal aging).

2. Heat hours above threshold: cumulative hours in a rolling window where
   the ambient temperature exceeds a configurable threshold (default 35°C).

References
----------
IEEE C57.91-2011, Section 5.1 (Normal Insulation Life and Aging)
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from climagrid.features.hourly import hourly_measure, rolling_hours

# IEEE C57.91 Arrhenius constants for normal aging (thermally upgraded paper)
_EA_OVER_K = 15000.0   # E_A / k_B in Kelvin  (derived from IEEE constants)
_T_REF_K = 383.15      # Reference hotspot temperature: 110°C = 383.15 K (IEEE C57.91)


class ThermalStressIndex:
    """
    Computes transformer thermal aging features from ambient temperature data.

    Parameters
    ----------
    temp_col:
        Column name for ambient temperature in °C.
    hotspot_rise:
        Hotspot temperature rise above ambient in °C. The 25°C default is an assumed rise, independent of load.
    heat_threshold_c:
        Temperature threshold in °C for counting heat-stress hours.
        Default 35°C is a screening threshold.
    rolling_window_h:
        Rolling window size in hours for cumulative heat-hour calculation.
        Default 168 (one week).

    Example
    -------
    >>> tsi = ThermalStressIndex()
    >>> df = tsi.compute(asset_env_df)
    >>> df[["feat_thermal_aging_factor", "feat_heat_hours_above_35c"]]
    """

    def __init__(
        self,
        temp_col: str = "hrrr_temperature_2m",
        hotspot_rise: float = 25.0,
        heat_threshold_c: float = 35.0,
        rolling_window_h: int = 168,
    ):
        self._temp_col = temp_col
        self._hotspot_rise = hotspot_rise
        self._heat_threshold_c = heat_threshold_c
        self._rolling_window_h = rolling_window_h

    def compute(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Return a copy with thermal stress columns.

        The DataFrame must contain a temperature column in °C and an
        'asset_id' column for grouping. Timestamps are sorted per asset for window calculations.

        Parameters
        ----------
        df:
            Asset-level environmental DataFrame from AssetEnvironmentJoiner.

        Returns
        -------
        pd.DataFrame
            Input df with two new columns added:
            - feat_thermal_aging_factor
            - feat_heat_hours_above_35c
        """
        df = df.copy()

        temp_c = hourly_measure(df, self._temp_col, "nasa_temperature_2m")
        temp_c = temp_c.where(temp_c > -273.15)
        hotspot_c = temp_c + self._hotspot_rise
        hotspot_k = (hotspot_c + 273.15).where(hotspot_c > -273.15)

        # Arrhenius FAA: ratio of aging rate at observed vs. reference temperature
        df["feat_thermal_aging_factor"] = np.exp(
            _EA_OVER_K * (1.0 / _T_REF_K - 1.0 / hotspot_k)
        )

        above = temp_c.gt(self._heat_threshold_c).astype(float).where(temp_c.notna())
        df["feat_heat_hours_above_35c"] = rolling_hours(df, above, self._rolling_window_h)
        return df
