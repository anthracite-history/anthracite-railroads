# Anthracite Railroads of Pennsylvania

A historical map of the railroads of Pennsylvania's anthracite coal region, from the first gravity roads of the 1820s to today. Companion to [Anthracite Collieries of Pennsylvania](https://anthracite-history.github.io/anthracite-collieries/).

Static site: Leaflet + GeoJSON, no build step.

- `index.html`, `about.html`, `css/`, `js/`: the site.
- `data/`: everything the map draws. The format is in [DATA-FORMAT.md](DATA-FORMAT.md).
- `check-data.ps1`: checks the data. Run it before every commit:
  `powershell -ExecutionPolicy Bypass -File check-data.ps1`
- `serve.ps1`: preview the site at http://localhost:8000.
- `tools/update-collieries-index.ps1`: refresh the list of colliery ids from the collieries site.
- `tools/build_*.py`, `tools/import_colliery_spurs.py`, `tools/import_osm_spurs.py`: rebuild line features from the saved sources (`build_nf_more.py` after `build_nf_mainlines.py`; run `build_wm_colliery_branches.py` and then `build_spur_links.py` after the spur imports). Then run `python -I tools/apply_dates.py` (researched years from `data/date-research.json`), `python -I tools/close_gaps.py`, `python -I tools/connectivity.py --prune` and finally `python -I tools/build_points.py` (stations, tunnels and yards, placed on the lines).

## Rules

- Every spur, branch and siding must join a main line through a junction seen on a named map and recorded in `data/junctions.json`. Being near a line doesn't count. Lines without one are kept off the map and listed in `data/not-yet-mapped.json`.
- No invented geometry. Every line and point is traced from a named map or dataset listed in its sources. What can't be located goes in `data/not-yet-mapped.json`.
- Free, public sources only. OpenStreetMap data is credited under the ODbL and checked against the old maps.
- No sounds.
