"""
FreezeThawtCycleCounter: counts freeze-thaw transitions in a rolling window.

Freeze-thaw cycling causes fatigue in:
- Overhead conductors (galloping, vibration)
- Insulator strings and polymer housings (moisture ingress, cracking)
- Wood and composite pole foundations (frost heave)
- Underground cable sheathing (ground movement)

Each observed threshold crossing contributes half a cycle. Gaps break adjacency.
"""

from __future__ import annotations

import pandas as pd

from climagrid.features.hourly import hourly_measure, rolling_hours


class FreezeThawtCycleCounter:
    """
    Counts freeze-thaw transitions from an hourly temperature time series.

    Parameters
    ----------
    temp_col:
        Column containing temperature in °C.
    freeze_threshold_c:
        Temperature below which the asset is considered "frozen".
        Default 0°C (water freezing point).
    rolling_window_h:
        Rolling window in hours over which to count cycles.
        Default 720 (30 days).

    Example
    -------
    >>> ftc = FreezeThawtCycleCounter()
    >>> df = ftc.compute(asset_env_df)
    >>> df["feat_freeze_thaw_cycles"]
    """

    def __init__(
        self,
        temp_col: str = "hrrr_temperature_2m",
        freeze_threshold_c: float = 0.0,
        rolling_window_h: int = 720,
    ):
        self._temp_col = temp_col
        self._freeze_threshold_c = freeze_threshold_c
        self._rolling_window_h = rolling_window_h

    def compute(self, df: pd.DataFrame) -> pd.DataFrame:
        """Add feat_freeze_thaw_cycles column. Returns a copy."""
        df = df.copy()

        temp = hourly_measure(df, self._temp_col, "nasa_temperature_2m")
        frozen = temp.lt(self._freeze_threshold_c).astype(float).where(temp.notna())
        df["feat_freeze_thaw_cycles"] = rolling_hours(
            df, frozen, self._rolling_window_h, crossings=True
        )
        return df
