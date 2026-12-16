# Independent evaluation and GIS exchange

A reviewer can test the calculation, inspect the GIS output and record a decision using the supplied synthetic reference cases. The locations, equipment and observations do not represent actual utility infrastructure or operational records. The exercise uses files and an isolated browser session. It requires no access to a utility network, account, license server or live weather service. Follow local software and data policies when choosing where to run it.

## Browser walkthrough

1. In **Methodology**, open **Verify the calculations**. Expand each row and work through the arithmetic. The checks use a separate six-site dataset. They never read or update the working register.
2. Download the **Evaluation kit**. Extract the ZIP. Inspect the CSVs as text to preserve leading zeros. The expected results are hand-authored. The computed GeoJSON comes from the running engine. Verify the included SHA-256 hashes if available. The checksums detect file changes and provide no publisher authentication.
3. For a full import test use a new browser profile in browser-isolated mode, or a separate local data directory. Import `assets.csv` followed by `weather.csv`. Importing files selects the utility workspace and can update matching IDs. Use only this synthetic kit on the shared preview.
4. Expect six sites, four scored, one high, three elevated, and two unscored. Check that 0008 scores 70 from just one simultaneous heating sample. Open **Indicator coverage** in its asset record. Check that 0011 stays unknown despite 23 hot hours.
5. In **Reports** select **All assets** and **Export GeoJSON**. Compare against `computed.geojson` using the text key. Compare geometry, scores, band, driver and driver hours. The reimported kit has imported-file provenance. The packaged reference is labeled synthetic. CSV and printed maintenance reports can include crew notes. The GIS export deliberately omits them.
6. In a fresh copy change one 35 °C sample at 0007 to 36 °C. Expect 54. In a separate fresh replay remove that sample. Expect an unknown result. Reimporting a shorter observation file into an existing register preserves previous observations at omitted hours.

## Reproduce with the SDK or CLI

Use the [operations build](operations.md) of this branch. From the extracted kit directory the following commands use local files. The CLI requires a new output filename.

```bash
climagrid screen --assets assets.csv --weather weather.csv -o screen.geojson
climagrid screen --assets assets.csv --weather weather.csv -o detail.json
```

```python
import climagrid
result = climagrid.screen("assets.csv", "weather.csv")
layer = climagrid.exposure_geojson(result)
```

The full JSON contains the coverage by indicator, asset history and persistence outlook. The GIS file contains one latest-day record per selected site. To test a different ID property in an incoming layer, use `--assets sites.geojson --id-field FacilityKey`. Both paths use the dashboard's input bounds and validation. The original `fetch`, `report` and `forecast` commands have distinct purposes described in the [audit](engineering_audit.md).

## How to work alongside existing systems

Keep equipment identity, network connectivity, work authorization and customer information in the utility's systems of record. Copy a minimal point layer into an evaluation directory. Join the resulting exposure attributes back to a **copy** using a stable key. Have the GIS administrator reconcile counts and a planner review candidates before any manual work-order decision.

**NISC.** NISC documents use of ArcGIS Server and ArcGIS Dashboards in its Operations solution. This supports exploring a file handoff with the utility's GIS staff. A local administrator must confirm which exports, permissions, persistent keys, data dictionaries and work-order interfaces are available in that installation. No NISC credentials, APIs, proprietary formats or write-back are used by ClimaGrid. [NISC on its ArcGIS relationship](https://www.nisc.coop/press-release/nisc-receives-esris-integrating-arcgis-award-at-esri-partner-conference-for-exceptional-achievement/)

**ArcGIS Pro.** On an authorized copy, use Features To JSON with GeoJSON, WGS84 projection and field names. Export point features with one text key. Check for a legacy `crs` member and export RFC 7946 coordinates if necessary. Select the ID property in **Import assets**. To examine the output, use JSON To Features with POINT and a new feature class. Confirm that the first feature and the output schema give the intended numeric types, especially when scores are null. Check values after conversion. This is a proposed test procedure based on Esri documentation. In GDAL/OGR 3.10.3 a GeoJSON → GeoPackage → GeoJSON round trip preserved all six points and text keys, four scores and two nulls. Vendor application behavior needs verification. [Features To JSON](https://pro.arcgis.com/en/pro-app/3.6/tool-reference/conversion/features-to-json.htm) · [JSON To Features](https://pro.arcgis.com/en/pro-app/3.5/tool-reference/conversion/json-to-features.htm)

**Other GIS and maintenance systems.** A GIS reader can inspect GeoJSON directly. The CSV report is available for a staged table import. Explicitly import IDs as text, including numeric-looking keys. Spreadsheet-safe reports may prefix formula-like text with an apostrophe. Reconcile such keys against the GeoJSON before joining. Never assume OBJECTID survives a copy or transformation.

### File contract

- Use a UTF-8 `.geojson` FeatureCollection of WGS84 Points, ordered longitude then latitude. An optional numeric altitude is ignored. Project local planar data first. Select a representative point for each span and retain the reference to the original geometry. There is no line traversal or network topology inference. [RFC 7946](https://www.rfc-editor.org/rfc/rfc7946)
- The chosen property must be a nonempty unique text or safe integer key. Text is trimmed, case is preserved, and long numeric keys must be exported as strings. Names and classes use the optional canonical properties in the [equipment template](operations.md). Geometry takes precedence over duplicate coordinate attributes. Other attributes are discarded by the server. Remove sensitive properties **before** uploading.
- Outputs include `asset_id`, `asset_type`, `score` (0–100 or null), `band`, `driver`, `driver_value`, `driver_unit`, `driver_hours`, `driver_source`, `sample_hours`, `data_as_of` (fleet timestamp), `observed_at` (site timestamp), `peak_at` (first peak of the leading indicator, null for heat counts and unknown scores), `policy` and `dataset`. Times are ISO 8601 UTC strings or null. A null score must remain unknown throughout a join. IDs and exact coordinates remain sensitive even after notes are removed.
- Each file is limited to 2 MiB. Up to 1,000 equipment points and 50,000 observations per weather dataset are supported. Asset and hour collisions update existing records across imports. Moving a site with attached weather requires a new key. Keep a versioned copy of the source, unit conversions and crosswalk.

## Independent sign-off record

| Review item | Evidence to retain | Stop and investigate when |
| --- | --- | --- |
| Reproducibility | Branch commit, policy, kit hash, software versions, expected and actual results | Any changed score, class, unknown state or input count lacks an explanation |
| GIS identity | Reader and version, CRS, unique/non-null key counts, unmatched and duplicate rows, sample point overlay | Any unexpected many-to-one join, shifted point or lost zero |
| Engineering interpretation | Check one heat day, one line sample, calibration assumptions and the two missing-data cases | A reviewer reads the score as a condition measurement, loading limit or probability |
| Prospective trial | Freeze thresholds and a time window before looking at outcomes. Record review capacity, candidates, independent field observations and reasons for overrides | Inputs or labels depend on information unavailable at the decision time |

Record reviewer, date, discrepancies, reproducible steps, severity, resolution and disposition. The reviewer can share only the synthetic case ID, software version and discrepancy. Use the [public forecast replay](validation_notes.md) for a separate statistical exercise. Real-world performance evaluation should compare a fixed-capacity shortlist with current practice and simple weather thresholds, sample unflagged sites too, and account for site clustering, season, load and missing inspections. Retain utility data inside the approved environment.

## Technical feedback and pilot inquiries

Send a sanitized summary to [temidire_adesiji@brown.edu](mailto:temidire_adesiji@brown.edu). Include only synthetic examples. ClimaGrid is an independent open-source project. Use of a Brown University email address does not imply university sponsorship or endorsement.
