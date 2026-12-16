"""
SoilSaturationIndex: ground stability proxy for buried cables and pole foundations.

High soil saturation increases risk of:
- Pole foundation heave and subsidence (distribution poles)
- Underground cable sheath damage from soil movement
- Increased corrosion rate for grounding systems
- Reduced insulation resistance in underground duct banks

The index combines USDA NRCS soil moisture with precipitation accumulation
when direct soil moisture readings are unavailable.
"""

from __future__ import annotations

import pandas as pd

from climagrid.features.hourly import hourly_measure, rolling_hours


class SoilSaturationIndex:
    """
    Computes normalized soil saturation index [0, 1].

    Strategy
    --------
    1. If NRCS soil moisture % is available, normalize against field capacity
       (nominally 40% VWC for loam soils; configurable).
    2. If NRCS data is unavailable, estimate from cumulative precipitation
       using a simple linear proxy (saturates at 100mm cumulative precip
       over the rolling window).

    Parameters
    ----------
    soil_col:
        NRCS volumetric soil moisture column (%).
    precip_col:
        Precipitation column for fallback estimation.
    field_capacity_pct:
        Volumetric water content at field capacity (%). Default 40%.
    wilting_point_pct:
        Volumetric water content at wilting point (%). Default 12%.
    rolling_window_h:
        Rolling window for precipitation accumulation fallback.

    Example
    -------
    >>> ssi = SoilSaturationIndex()
    >>> df = ssi.compute(env_df)
    >>> df["feat_soil_saturation_index"]
    """

    def __init__(
        self,
        soil_col: str = "nrcs_soil_moisture_pct",
        precip_col: str = "hrrr_precipitation_rate",
        field_capacity_pct: float = 40.0,
        wilting_point_pct: float = 12.0,
        rolling_window_h: int = 72,
        precip_saturation_mm: float = 100.0,
    ):
        self._soil_col = soil_col
        self._precip_col = precip_col
        self._field_capacity_pct = field_capacity_pct
        self._wilting_point_pct = wilting_point_pct
        self._rolling_window_h = rolling_window_h
        self._precip_saturation_mm = precip_saturation_mm

    def compute(self, df: pd.DataFrame) -> pd.DataFrame:
        """Add feat_soil_saturation_index column [0, 1]. Returns a copy."""
        df = df.copy()

        if not 0 <= self._wilting_point_pct < self._field_capacity_pct <= 100 or not self._precip_saturation_mm > 0:
            raise ValueError("Check soil moisture bounds and precipitation scale.")
        if self._soil_col in df and df[self._soil_col].notna().any():
            moisture = df[self._soil_col].astype(float)
            span = self._field_capacity_pct - self._wilting_point_pct
            index = (moisture.where(moisture.between(0, 100)) - self._wilting_point_pct) / span
        else:
            rain = hourly_measure(df, self._precip_col, "nasa_precipitation")
            index = rolling_hours(df, rain.where(rain >= 0), self._rolling_window_h) / self._precip_saturation_mm
        df["feat_soil_saturation_index"] = index.clip(0, 1)
        return df
