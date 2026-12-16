"""Offline arithmetic checks against fixed, hand-worked synthetic cases."""

import csv
import hashlib
import io
import zipfile
from functools import lru_cache
from pathlib import Path

from climagrid.exchange import exposure_geojson, screen

REFERENCE = Path(__file__).with_name("reference")


@lru_cache(maxsize=1)
def reference_screen() -> dict:
    return screen(REFERENCE / "assets.csv", REFERENCE / "weather.csv")


def reference_checks() -> dict:
    result = reference_screen()
    actual = {asset["asset_id"]: asset for asset in result["assets"]}
    comparisons = []
    with (REFERENCE / "expected.csv").open(encoding="utf-8") as expected:
        for case in csv.DictReader(expected):
            asset = actual.get(case["asset_id"], {})
            fields = {
                "score": int(case["score"]) if case["score"] else None,
                "band": case["band"],
                "driver": case["driver"],
                "driver_hours": int(case["driver_hours"]),
            }
            comparisons.append(
                {
                    "id": case["asset_id"],
                    "name": asset.get("name", case["asset_id"]),
                    "expected": fields["score"],
                    "computed": asset.get("score"),
                    "calculation": case["calculation"],
                    "matches": all(
                        key in asset and asset[key] == value
                        for key, value in fields.items()
                    ),
                }
            )
    return {"policy": result["policy"], "checks": comparisons}


def reference_archive() -> bytes:
    files = {
        name: (REFERENCE / name).read_bytes()
        for name in (
            "assets.csv",
            "weather.csv",
            "expected.csv",
            "README.txt",
            "PILOT.txt",
            "FEEDBACK.txt",
        )
    }
    files["computed.geojson"] = exposure_geojson(
        {**reference_screen(), "mode": "demo"}
    ).encode()
    files["SHA256SUMS"] = "".join(
        f"{hashlib.sha256(body).hexdigest()}  {name}\n" for name, body in files.items()
    ).encode()
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w") as archive:
        for name, body in files.items():
            archive.writestr(
                zipfile.ZipInfo(name), body, compress_type=zipfile.ZIP_DEFLATED
            )
    return output.getvalue()
