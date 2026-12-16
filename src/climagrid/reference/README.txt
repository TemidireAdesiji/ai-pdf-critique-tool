ClimaGrid independent arithmetic checks · daily-exposure-v1
The six synthetic reference cases do not represent actual utility infrastructure
or operational records. No utility data is required.

1. Open expected.csv in a text editor. Work through each calculation using
   weather.csv. Treat IDs as text and timestamps as hour starts in UTC.
2. Compare the expected results with the properties in computed.geojson.
   A blank expected score maps to JSON null. It must never become zero.
3. To replay locally with the ClimaGrid evaluation build, use a fresh folder
   and run this command from the extracted directory.

   climagrid screen --assets assets.csv --weather weather.csv -o replay.geojson

4. Open the replay as a point layer in a GIS. Check that 0007 is at longitude
   -120.3 and latitude 47.4 and all six IDs retain their leading zeros.
   For a browser replay, import assets.csv then weather.csv into an empty
   utility workspace. Under Reports choose All assets and export GeoJSON.
   Compare by asset_id. File ordering may differ.
5. On a copy change the final 35 °C hour for 0007 to 36 °C. Expect a score
   of 54. Remove that row in a fresh replay and expect an unknown score.

Record the software version, policy, input hashes, discrepancies, GIS reader
and decision in your review. SHA256SUMS covers the included files. It checks
file integrity only. A match checks arithmetic and exchange behavior. Field
validity, forecast accuracy and inspection thresholds need separate evidence.
