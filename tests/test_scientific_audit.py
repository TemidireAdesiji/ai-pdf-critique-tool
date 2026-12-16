"""Regression checks for exposure semantics, time, geography and file exchange."""

import hashlib
import io
import json
import zipfile
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd
import pytest
from click.testing import CliRunner

import climagrid
from climagrid.assets.joiner import AssetEnvironmentJoiner
from climagrid.assets.registry import AssetRegistry
from climagrid.cli import main
from climagrid.evaluation import REFERENCE, reference_archive, reference_checks
from climagrid.exchange import point_assets
from climagrid.features import (
    ConductorSagIndex,
    FreezeThawtCycleCounter,
    IceLoadingRisk,
    SoilSaturationIndex,
    ThermalStressIndex,
    WildfireProximityScore,
)
from climagrid.forecasting import ForecastConfig, rolling_origin_splits
from climagrid.forecasting.dataset import _aggregate_daily, _cache_path
from climagrid.operations.analytics import analyze_assets
from climagrid.outputs.report import _build_html, rank_assets
from climagrid.sources.nasa_power import NasaPowerAdapter
from climagrid.sources.usda_nrcs import NrcsAdapter

UTC = timezone.utc
ORIGIN = datetime(2024, 7, 15, tzinfo=UTC)


def test_daily_summaries_and_missing_wind_cannot_substitute_for_hourly_inputs():
    daily = pd.DataFrame(
        {
            "ncei_temperature_max": [40],
            "ncei_precipitation_daily": [80],
            "ncei_wind_speed": [10],
        }
    )
    for model in (
        ConductorSagIndex(),
        IceLoadingRisk(),
        ThermalStressIndex(),
        FreezeThawtCycleCounter(),
        SoilSaturationIndex(),
    ):
        assert model.compute(daily).filter(like="feat_").isna().all().all()
    hourly = pd.DataFrame(
        {
            "nasa_temperature_2m": [0, 38],
            "nasa_solar_irradiance_ghi": [0, 800],
            "nasa_precipitation": [10, 0],
        }
    )
    for model in (ConductorSagIndex(), IceLoadingRisk()):
        assert model.compute(hourly).filter(like="feat_").isna().all().all()
    hourly["nasa_wind_speed_10m"] = [10, 3]
    hourly.loc[0, "nasa_precipitation"] = np.nan
    assert pd.isna(IceLoadingRisk().compute(hourly).iloc[0].feat_ice_loading_risk)


def test_time_windows_keep_original_order_do_not_cross_gaps_and_reject_duplicates():
    frame = pd.DataFrame(
        {
            "asset_id": ["x"] * 5,
            "timestamp": [ORIGIN + timedelta(hours=i) for i in (24, 0, 1, 2, 3)],
            "nasa_temperature_2m": [36, 40, -1, np.nan, 39],
            "nasa_precipitation": [0, 100, 0, np.nan, 0],
        },
        index=[4, 4, 6, 8, 7],
    )
    model = ThermalStressIndex(rolling_window_h=5)
    result = model.compute(frame)
    assert result.index.equals(frame.index)
    np.testing.assert_allclose(
        result.feat_heat_hours_above_35c, [1, 1, 1, np.nan, 2], equal_nan=True
    )
    assert (
        model.compute(
            pd.DataFrame({"hrrr_temperature_2m": [85]})
        ).feat_thermal_aging_factor.iloc[0]
        == 1
    )
    cycles = FreezeThawtCycleCounter(rolling_window_h=5).compute(frame)
    np.testing.assert_allclose(
        cycles.feat_freeze_thaw_cycles, [0, 0, 0.5, np.nan, 0.5], equal_nan=True
    )
    assert (
        SoilSaturationIndex(rolling_window_h=5)
        .compute(frame)
        .iloc[0]
        .feat_soil_saturation_index
        == 0
    )
    with pytest.raises(ValueError, match="Duplicate"):
        model.compute(pd.concat([frame, frame]))


def test_geographic_match_at_antimeridian_and_polar_latitudes():
    frame = pd.DataFrame(
        {"lat": [80, 80.4], "lon": [-179, 179.9], "temperature": [38, 20]}
    )
    joined = AssetEnvironmentJoiner(max_distance_km=25).join_point(80, 179.9, frame)
    assert joined.iloc[0].temperature == 38


@pytest.mark.parametrize("rows", ["a,1,2\\na,5,4", " ,4,5", "a,91,1", "a,1,181"])
def test_registry_invalid_keys_and_ranges(tmp_path, rows):
    file = tmp_path / "a.csv"
    file.write_text("asset_id,lat,lon\n" + rows.replace("\\n", "\n"))
    with pytest.raises(ValueError):
        AssetRegistry(file)


def test_windowed_fire_membership_excludes_later_and_contained_events():
    df = pd.DataFrame(
        {
            "lat": [47] * 3,
            "lon": [-120] * 3,
            "timestamp": pd.date_range(ORIGIN, periods=3, freq="h"),
        }
    )
    fires = pd.DataFrame(
        [
            {
                "fire_discovery_dt": df.timestamp[1],
                "fire_contained_dt": df.timestamp[2],
                "fire_centroid_lat": 47,
                "fire_centroid_lon": -120,
                "fire_active": False,
                "fire_area_ha": 1,
            }
        ]
    )
    result = WildfireProximityScore().compute(df, fires)
    assert result.feat_wildfire_proximity.tolist() == [0, 1, 0]


def test_provider_unit_offset_and_nonidentical_parameter_keys():
    data = [
        {
            "data": [
                {
                    "stationElement": {"elementCode": name, "storedUnitCode": unit},
                    "values": [{"date": "2024-07-14 18:00", "value": value}],
                }
                for name, unit, value in (
                    ("STO", "degF", 68),
                    ("WTEQ", "in", 2),
                    ("SMS", "pct", 35),
                )
            ]
        }
    ]
    frame = NrcsAdapter()._parse_response(
        data, 31, -97, 5, timezone(timedelta(hours=-6))
    )
    assert frame.timestamp.iloc[0] == ORIGIN
    assert frame.nrcs_soil_temperature.iloc[0] == 20
    assert frame.nrcs_snow_water_equivalent.iloc[0] == 50.8
    weather = NasaPowerAdapter()._parse_response(
        {
            "properties": {
                "parameter": {"T2M": {"2024071500": 21}, "WS10M": {"2024071501": 2}}
            }
        },
        47,
        -120,
    )
    assert len(weather) == 2 and pd.isna(weather.nasa_temperature_2m.iloc[1])


def test_forecast_incomplete_days_cache_identity_and_temporal_separation(tmp_path):
    config = ForecastConfig(cache_dir=tmp_path, embargo_days=0)
    with pytest.raises(ValueError):
        ForecastConfig(lags=[-1])
    with pytest.raises(ValueError):
        ForecastConfig(quantiles=[0.1, 0.101, 0.5, 0.9])
    df = pd.DataFrame(
        {
            "asset_id": ["007"] * 23,
            "lat": 47,
            "lon": -120,
            "timestamp": pd.date_range(ORIGIN, periods=23, freq="h"),
            config.targets[0]: 1.0,
        }
    )
    day = _aggregate_daily(df, config)
    assert pd.isna(day[config.targets[0]].iloc[0])
    assert day[config.targets[0] + "_hours"].iloc[0] == 23
    paths = []
    for lat in (45, 46):
        file = tmp_path / "a.csv"
        file.write_text(f"asset_id,lat,lon\n007,{lat},1")
        paths.append(_cache_path(AssetRegistry(file), ORIGIN, ORIGIN, config))
    assert paths[0] != paths[1]
    dates = list(pd.date_range(ORIGIN, periods=60, freq="D").delete(-4))
    train, test = rolling_origin_splits(dates, config, n_splits=1, test_size_days=7)[0]
    assert len(test) == 6 and max(train) + timedelta(days=7) < min(test)


def test_trace_distinguishes_weather_rows_from_concurrent_inputs():
    rows = [
        {
            "timestamp": (ORIGIN + timedelta(hours=h)).isoformat(),
            "asset_id": "L",
            "wind_m_s": 4,
            "origins": {"wind_m_s": "NASA POWER"},
        }
        for h in range(24)
    ]
    rows[1].update(temperature_c=44)  # Hottest hour lacks solar.
    rows[0].update(temperature_c=40, solar_w_m2=800)
    rows[0]["origins"].update(temperature_c="Weather CSV", solar_w_m2="NASA POWER")
    asset = analyze_assets([{"asset_id": "L", "asset_type": "overhead_line"}], rows)[
        "assets"
    ][0]
    assert (asset["score"], asset["sample_hours"], asset["driver_hours"]) == (70, 24, 1)
    assert asset["driver_source"] == "NASA POWER, Weather CSV"
    assert asset["peak_at"] == ORIGIN.isoformat()
    assert asset["peak_inputs"] == [
        {"field": "temperature_c", "value": 40, "source": "Weather CSV"},
        {"field": "wind_m_s", "value": 4, "source": "NASA POWER"},
        {"field": "solar_w_m2", "value": 800, "source": "NASA POWER"},
    ]


def test_evaluation_kit_is_reproducible_and_cli_matches_sdk(tmp_path):
    assert len(reference_checks()["checks"]) == 6 and all(
        item["matches"] for item in reference_checks()["checks"]
    )
    archive = reference_archive()
    assert archive == reference_archive()
    with zipfile.ZipFile(io.BytesIO(archive)) as f:
        for line in f.read("SHA256SUMS").decode().splitlines():
            expected, name = line.split()
            assert hashlib.sha256(f.read(name)).hexdigest() == expected
    output = tmp_path / "layer.geojson"
    args = [
        "screen",
        "--assets",
        str(REFERENCE / "assets.csv"),
        "--weather",
        str(REFERENCE / "weather.csv"),
        "-o",
        str(output),
    ]
    result = CliRunner().invoke(main, args)
    assert result.exit_code == 0, result.output
    assert CliRunner().invoke(main, args).exit_code != 0
    screened = climagrid.screen(REFERENCE / "assets.csv", REFERENCE / "weather.csv")
    assert output.read_text() == climagrid.exposure_geojson(screened)
    assert [r["asset_id"] for r in point_assets(output.read_bytes())] == [
        f"{i:04d}" for i in range(7, 13)
    ]
    assert json.loads(output.read_text())["features"][-1]["properties"]["score"] is None


def test_geojson_rejects_ambiguous_or_unsupported_points():
    feature = {
        "type": "Feature",
        "properties": {"KEY": "0007", "lat": 3, "note": "private"},
        "geometry": {"type": "Point", "coordinates": [-121, 47]},
    }

    def layer(**kwargs):
        return json.dumps(
            {"type": "FeatureCollection", "features": [feature], **kwargs}
        ).encode()

    assert point_assets(layer(), "KEY") == [
        {"asset_id": "0007", "lat": 47, "lon": -121}
    ]
    with pytest.raises(ValueError, match="Duplicate"):
        point_assets(layer(features=[feature, feature]), "KEY")
    with pytest.raises(ValueError, match="WGS84"):
        point_assets(layer(crs={}), "KEY")
    for geometry in (
        {"type": "LineString", "coordinates": []},
        {"type": "Point", "coordinates": [0, 91]},
        {"type": "Point", "coordinates": [True, 45]},
        None,
    ):
        with pytest.raises(ValueError):
            point_assets(layer(features=[{**feature, "geometry": geometry}]), "KEY")


def test_sdk_html_escapes_equipment_and_user_supplied_markup():
    df = pd.DataFrame(
        {
            "asset_id": ["<image>"],
            "asset_type": ["<b>"],
            "feat_thermal_aging_factor": [0.1],
        }
    )
    page = _build_html(rank_assets(df), "<title>", "<period>", 1, None)
    for tag in ("image", "b", "title", "period"):
        assert f"&lt;{tag}&gt;" in page
