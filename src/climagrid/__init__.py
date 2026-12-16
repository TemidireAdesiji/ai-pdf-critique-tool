"""
climagrid: Climate data, grid-ready.

Open-source Python toolkit that converts public NOAA, NASA, USDA, and
U.S. Forest Service data into standardized environmental stress features
for electric utility predictive maintenance systems.

Designed for rural electric cooperatives and municipal utilities.

License: Apache 2.0
"""

from importlib.metadata import PackageNotFoundError, version

from climagrid.exchange import exposure_geojson, screen
from climagrid.forecasting import ForecastConfig, forecast
from climagrid.pipeline.orchestrator import run
from climagrid.schema import schema_summary, validate_dataframe

try:
    __version__ = version("climagrid")
except PackageNotFoundError:
    __version__ = "uninstalled"
__all__ = [
    "ForecastConfig",
    "forecast",
    "screen",
    "exposure_geojson",
    "run",
    "schema_summary",
    "validate_dataframe",
]
