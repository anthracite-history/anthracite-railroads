# Downloaded datasets

Kept so the build scripts in `tools/` give the same result every time.

- `osm-western-middle-2026-11-11.json`: railway ways from OpenStreetMap via the Overpass API, bounding box 40.70,-76.70 to 40.93,-76.02. © OpenStreetMap contributors, Open Database License (ODbL), https://www.openstreetmap.org/copyright
- `penndot-raillines-western-middle-2026-11-11.geojson`: PennDOT "raillines" open data layer for the same box, https://gis.penndot.pa.gov/arcgis/rest/services/opendata/raillines/MapServer/0

USGS topo sheets are large and are not committed. `data/sheets.json` has the download link for each one; save them in `sheets/`.
