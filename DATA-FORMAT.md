# Data format

Everything the map draws comes from the files in `data/`. `check-data.ps1` enforces the rules on this page and is run before every commit.

| File | What it holds |
| --- | --- |
| `lines.geojson` | Track. One feature per stretch of line that shares the same owners, dates and source. |
| `points.geojson` | Stations, yards, tunnels, bridges, coal pockets, coaling towers, roundhouses, junctions, wrecks. |
| `railroads.json` | The railroads a line can belong to: id, name, legend color, legend group. |
| `sheets.json` | Every map sheet or dataset that geometry was traced from. |
| `collieries-index.json` | Snapshot of colliery ids and names from the collieries site (rebuilt by `tools/update-collieries-index.ps1`). |
| `not-yet-mapped.json` | Lines and places known to have existed that can't be located from a named map yet. Never drawn. |

## The one rule that matters

**No invented geometry.** Every feature names the map or dataset its shape came from (`located`), and that same map appears in its `sources`. If a line can't be traced from a real map, it goes in `not-yet-mapped.json` instead.

## A feature

Lines and points use the same properties. Example (the values here only show the shape; they have not been checked):

```json
{
  "type": "Feature",
  "properties": {
    "id": "mauch-chunk-switchback-down-track",
    "name": "Mauch Chunk Switchback, down track",
    "kind": "gravity",
    "field": "Southern",
    "towns": ["Summit Hill", "Jim Thorpe"],

    "owners": [
      { "railroad": "lcn", "from": 1827, "to": 1929, "note": "Built as the Mauch Chunk & Summit Hill Railroad" },
      { "railroad": "shortline", "from": 1929, "to": 1933, "note": "Mauch Chunk Switchback Railway Co." }
    ],
    "opened": 1827,
    "abandoned": 1933,
    "status": "rail-trail",
    "trail": { "name": "Switchback Railroad Trail", "url": "https://..." },
    "gauge_in": 42,

    "collieries": [],
    "history": "Two or three plain sentences.",

    "sources": [
      { "title": "USGS Mauch Chunk, PA 1:62,500 quadrangle, 1893", "url": "https://ngmdb.usgs.gov/...", "sheet": "usgs-mauch-chunk-1893-62k" },
      { "title": "Lehigh Coal & Navigation Co., annual report for 1828", "url": "https://hdl.handle.net/..." }
    ],
    "located": {
      "method": "traced-topo",
      "sheet": "usgs-mauch-chunk-1893-62k",
      "accuracy_m": 40,
      "note": "Checked against the trail on current imagery."
    }
  },
  "geometry": { "type": "LineString", "coordinates": [[-75.80, 40.85], [-75.79, 40.85]] }
}
```

## Properties

| Property | Required | Rules |
| --- | --- | --- |
| `id` | yes | Lowercase words joined by hyphens. Unique across lines and points. Never changed once published, because links use it. |
| `name` | yes | What the railroad called it where known ("Mahanoy & Shamokin Branch"), otherwise a plain description. |
| `kind` | yes | Lines: `main`, `branch`, `spur`, `siding`, `plane`, `gravity`, `trolley`. Points: `station`, `yard`, `tunnel`, `bridge`, `coal-pocket`, `coaling-tower`, `roundhouse`, `junction`, `wreck`. |
| `field` | yes | `Northern`, `Eastern Middle`, `Western Middle`, `Southern`, or `Outlet` for main lines outside the coal fields. |
| `towns` | no | Town names, for search. |
| `owners` | yes | Oldest first. Each has `railroad` (an id from `railroads.json`), `from` and `to` (a year, or `null` when not known; `to: null` on the last one means "still"), and an optional `note` for the real corporate name, leases and so on. Use railroad `unknown` rather than guessing. |
| `principal` | no | The railroad id the line is best known under. Sets its color when "All years" is on; without it the longest-lasting owner is used. |
| `opened` | yes | Year the track opened, or `null` when not known. |
| `abandoned` | yes | Year it was abandoned or removed, or `null` when it is still there or not known. |
| `status` | yes | Today: `active`, `out-of-service`, `rail-trail`, `abandoned`, `unknown`. |
| `trail` | for rail-trails | `name`, and `url` if the trail has a page. |
| `gauge_in` | no | Gauge in inches, only when it is not standard gauge. |
| `collieries` | yes | Ids from the collieries site. `[]` for none. |
| `on_line` | no | Points only: the id of the mapped line the point sits on. The panels of both link to each other. |
| `history` | yes | A short history in plain words. |
| `sources` | yes | At least one. Each has `title`, usually `url`, and `sheet` when it is a map in `sheets.json`. |
| `located` | yes | `method`, `accuracy_m` (estimated, in meters), `sheet` (required for traced features), `osm` (the way ids, required for OpenStreetMap geometry), `checked` (sheet ids the shape was checked against; required for OpenStreetMap geometry), and an optional `note`. |

`located.method` is one of: `traced-topo`, `traced-mine-map`, `traced-valuation-map`, `osm`, `pasda`, `survey`.

Wrecks and other dated events use `opened` for the year of the event.

## Connected lines

Main lines, inclined planes and gravity roads are the network. A spur, branch, siding or trolley line is only drawn if it joins the network through a record in `data/junctions.json`:

```json
{"line": "spur-gilberton-colliery", "part": 0, "end": "end", "joins": "reading-st-nicholas-ashland", "kind": "junction",
 "checked": ["usgs-mahanoy-1893-62k"], "note": "The 1893 sheet draws the breaker tracks running into the main line here."}
```

- `kind` is `junction` (two tracks meet; `checked` must name the sheet the meeting was seen on) or `continuation` (one continuous track split into two features).
- `end` is `start` or `end` of the line; for a MultiLineString give `at` instead, the [lon, lat] of the end that joins (piece numbers change when pieces are taken off the map).
- The recorded end must lie within 75 m of the line it joins. Lying near a line is not enough on its own: tracks can run side by side or cross on a bridge without meeting.

`check-data.ps1` enforces this through `tools/connectivity.py`; `python -I tools/connectivity.py --prune` takes lines without a checked junction off the map and lists them in `not-yet-mapped.json`.

## Closing gaps

Where a line stops short of the line it really met, `data/gap-fills.json` holds the missing piece: either OpenStreetMap ways (`how: osm`) or points read off a USGS sheet (`how: traced-topo`), with the sheet(s) and the satellite imagery it was checked on. `tools/close_gaps.py` adds them to `lines.geojson` after the build scripts; it records a junction for each fill that reaches a different line.

## How the year slider reads this

- A feature is drawn for year Y when `opened <= Y` and (`abandoned` is `null` or `Y < abandoned`).
- A line whose status is `abandoned` but whose abandonment year isn't known yet is drawn for every year except today.
- Its color is the owner whose `from`–`to` covers Y. An owner after the first whose `from` is `null` is only counted for today.
- A feature with no `opened` year is drawn from the earliest owner `from` year (or for every year if that isn't known either), and its panel says the opening date isn't known yet.
- With "All years" switched on, everything is drawn, colored by `principal` if given, otherwise by the owner that held it longest.

When part of a line was abandoned earlier than the rest, or changed hands separately, it is split into separate features so each one has a single set of dates.

## Sheets

```json
"usgs-shenandoah-1950-24k": {
  "title": "USGS Shenandoah, PA quadrangle",
  "publisher": "U.S. Geological Survey",
  "year": 1950,
  "scale": 24000,
  "url": "link to the scan",
  "georef": "How it was lined up: e.g. 'topoView GeoTIFF, as published' or '6 control points, road intersections'",
  "rms_m": 12
}
```

Sheet ids are `publisher-name-year-scale`. `rms_m` is the fit error when the sheet was georeferenced by hand, and feeds the `accuracy_m` estimate on features traced from it.

## Not yet mapped

```json
{ "name": "Plane No. 3, Example Colliery", "railroad": "unknown", "field": "Western Middle",
  "why": "Named in the 1885 mine inspector's report but not shown on any sheet checked so far.",
  "leads": ["ICC valuation map V-12", "BMSA folio 4614"] }
```
