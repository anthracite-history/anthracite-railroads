# Checks the data files before every commit. Prints problems and exits 1, or prints "Data OK".
#   powershell -ExecutionPolicy Bypass -File check-data.ps1
# The rules are explained in DATA-FORMAT.md.
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$problems = New-Object Collections.Generic.List[string]
$thisYear = (Get-Date).Year

function Read-Json($path) { Get-Content $path -Raw -Encoding UTF8 | ConvertFrom-Json }
function Has($obj, $name) { $null -ne $obj -and $null -ne $obj.PSObject.Properties[$name] }
function Is-Year($v) { ($v -is [int] -or $v -is [long]) -and $v -ge 1800 -and $v -le $thisYear }
function Is-Number($v) { $v -is [int] -or $v -is [long] -or $v -is [double] -or $v -is [decimal] }

$LINE_KINDS  = 'main', 'branch', 'spur', 'siding', 'plane', 'gravity', 'trolley'
$POINT_KINDS = 'station', 'yard', 'tunnel', 'bridge', 'coal-pocket', 'coaling-tower', 'roundhouse', 'junction', 'wreck'
$STATUSES    = 'active', 'out-of-service', 'rail-trail', 'abandoned', 'unknown'
$FIELDS      = 'Northern', 'Eastern Middle', 'Western Middle', 'Southern', 'Outlet'
$METHODS     = 'traced-topo', 'traced-mine-map', 'traced-valuation-map', 'osm', 'pasda', 'survey'
$NEED_SHEET  = 'traced-topo', 'traced-mine-map', 'traced-valuation-map'
# The region plus the outlets to Philadelphia, New York harbor and tidewater.
$WEST = -78.0; $EAST = -73.6; $SOUTH = 39.5; $NORTH = 42.4

$railroads  = (Read-Json data\railroads.json).railroads
$groups     = (Read-Json data\railroads.json).groups
$sheets     = (Read-Json data\sheets.json).sheets
$collieries = (Read-Json data\collieries-index.json).collieries

foreach ($r in $railroads.PSObject.Properties) {
  if ($r.Name -notmatch '^[a-z0-9]+(-[a-z0-9]+)*$') { $problems.Add("railroads.json: bad id '$($r.Name)'") }
  if (-not $r.Value.name -or -not $r.Value.short) { $problems.Add("railroads.json: $($r.Name) needs name and short") }
  if ($r.Value.color -notmatch '^#[0-9a-fA-F]{6}$') { $problems.Add("railroads.json: $($r.Name) needs a #rrggbb color") }
  if (-not (Has $groups $r.Value.group)) { $problems.Add("railroads.json: $($r.Name) has unknown group '$($r.Value.group)'") }
}
foreach ($s in $sheets.PSObject.Properties) {
  if (-not $s.Value.title -or -not $s.Value.publisher) { $problems.Add("sheets.json: $($s.Name) needs title and publisher") }
  if ($null -ne $s.Value.year -and -not (Is-Year $s.Value.year)) { $problems.Add("sheets.json: $($s.Name) has a bad year") }
  if ($s.Value.url -notmatch '^https?://') { $problems.Add("sheets.json: $($s.Name) needs a link") }
}

function Check-Position($c, $id) {
  $c = @($c)
  if ($c.Count -ne 2 -or -not (Is-Number $c[0]) -or -not (Is-Number $c[1]) -or
      $c[0] -lt $WEST -or $c[0] -gt $EAST -or $c[1] -lt $SOUTH -or $c[1] -gt $NORTH) {
    $problems.Add("${id}: coordinate outside the region or malformed: $($c -join ', ')")
    return $false
  }
  return $true
}
function Check-LineString($coords, $id) {
  $coords = @($coords)
  if ($coords.Count -lt 2) { $problems.Add("${id}: a line needs at least 2 points"); return }
  $prev = $null
  foreach ($c in $coords) {
    if (-not (Check-Position $c $id)) { return }
    $key = "$($c[0]),$($c[1])"
    if ($key -eq $prev) { $problems.Add("${id}: repeated point $key"); return }
    $prev = $key
  }
}

$ids = @{}
$counts = @{ lines = 0; points = 0 }
foreach ($file in 'lines', 'points') {
  $geo = Read-Json "data\$file.geojson"
  if ($geo.type -ne 'FeatureCollection') { $problems.Add("$file.geojson is not a FeatureCollection") }
  $kinds = if ($file -eq 'lines') { $LINE_KINDS } else { $POINT_KINDS }
  $n = 0
  foreach ($f in @($geo.features)) {
    $n++
    $p = $f.properties
    $id = if ($p.id) { $p.id } else { "$file.geojson feature $n" }

    # id
    if (-not $p.id) { $problems.Add("${id}: no id") }
    elseif ($p.id -notmatch '^[a-z0-9]+(-[a-z0-9]+)*$') { $problems.Add("${id}: id must be lowercase words joined by hyphens") }
    elseif ($ids[$p.id]) { $problems.Add("Duplicate id: $id") }
    if ($p.id) { $ids[$p.id] = 1 }

    # geometry
    $g = $f.geometry
    if ($file -eq 'points') {
      if ($g.type -ne 'Point') { $problems.Add("${id}: must be a Point") } else { [void](Check-Position $g.coordinates $id) }
    } elseif ($g.type -eq 'LineString') { Check-LineString $g.coordinates $id }
    elseif ($g.type -eq 'MultiLineString') {
      if (@($g.coordinates).Count -lt 1) { $problems.Add("${id}: empty MultiLineString") }
      foreach ($part in @($g.coordinates)) { Check-LineString $part $id }
    } else { $problems.Add("${id}: must be a LineString or MultiLineString") }

    # required text
    if (-not $p.name) { $problems.Add("${id}: no name") }
    if ($kinds -cnotcontains $p.kind) { $problems.Add("${id}: kind '$($p.kind)' is not one of: $($kinds -join ', ')") }
    if ($FIELDS -cnotcontains $p.field) { $problems.Add("${id}: field '$($p.field)' is not one of: $($FIELDS -join ', ')") }
    if ($STATUSES -cnotcontains $p.status) { $problems.Add("${id}: status '$($p.status)' is not one of: $($STATUSES -join ', ')") }
    if (-not $p.history -or $p.history.Trim().Length -lt 20) { $problems.Add("${id}: needs a short history") }

    # years
    foreach ($k in 'opened', 'abandoned') {
      if (-not (Has $p $k)) { $problems.Add("${id}: '$k' is missing (use null when not known)") }
      elseif ($null -ne $p.$k -and -not (Is-Year $p.$k)) { $problems.Add("${id}: $k must be a year or null") }
    }
    if ($null -ne $p.opened -and $null -ne $p.abandoned -and $p.abandoned -lt $p.opened) { $problems.Add("${id}: abandoned before it opened") }
    if ($null -ne $p.abandoned -and $p.status -in 'active', 'out-of-service') { $problems.Add("${id}: has an abandoned year but status is '$($p.status)'") }

    # owners, oldest first
    $owners = @($p.owners)
    if ($owners.Count -lt 1) { $problems.Add("${id}: needs at least one owner (use railroad 'unknown' if not identified)") }
    $last = $null
    foreach ($o in $owners) {
      if (-not (Has $railroads $o.railroad)) { $problems.Add("${id}: owner '$($o.railroad)' is not in railroads.json") }
      foreach ($k in 'from', 'to') {
        if (-not (Has $o $k)) { $problems.Add("${id}: owner $($o.railroad) is missing '$k' (use null when not known)") }
        elseif ($null -ne $o.$k -and -not (Is-Year $o.$k)) { $problems.Add("${id}: owner $($o.railroad) '$k' must be a year or null") }
      }
      if ($null -ne $o.from -and $null -ne $o.to -and $o.to -lt $o.from) { $problems.Add("${id}: owner $($o.railroad) ends before it starts") }
      if ($null -ne $o.from -and $null -ne $last -and $o.from -lt $last) { $problems.Add("${id}: owners must be listed oldest first") }
      if ($null -ne $o.from) { $last = $o.from }
    }

    # optional extras
    if ((Has $p 'principal') -and $p.principal -and -not ($owners | Where-Object { $_.railroad -eq $p.principal })) { $problems.Add("${id}: principal '$($p.principal)' is not one of its owners") }
    if ((Has $p 'gauge_in') -and $null -ne $p.gauge_in -and (-not (Is-Number $p.gauge_in) -or $p.gauge_in -lt 18 -or $p.gauge_in -gt 72 -or $p.gauge_in -eq 56.5)) {
      $problems.Add("${id}: gauge_in is inches, and only for track that is not standard gauge (56.5)")
    }
    if ($p.status -eq 'rail-trail' -and -not $p.trail.name) { $problems.Add("${id}: a rail-trail needs trail.name") }
    if ((Has $p 'trail') -and $p.trail.url -and $p.trail.url -notmatch '^https?://') { $problems.Add("${id}: trail.url is not a link") }

    # collieries served
    if (-not (Has $p 'collieries')) { $problems.Add("${id}: 'collieries' is missing (use [] for none)") }
    foreach ($c in @($p.collieries)) {
      if ($c -and -not (Has $collieries $c)) { $problems.Add("${id}: unknown colliery '$c'") }
    }

    # sources
    $sources = @($p.sources)
    if ($sources.Count -lt 1) { $problems.Add("${id}: needs at least one source") }
    foreach ($s in $sources) {
      if (-not $s.title) { $problems.Add("${id}: a source has no title") }
      if ($s.url -and $s.url -notmatch '^https?://') { $problems.Add("${id}: source link is not http(s): $($s.url)") }
      if ($s.url -match 'newspapers\.com') { $problems.Add("${id}: Newspapers.com is not an allowed source") }
      if ($s.sheet -and -not (Has $sheets $s.sheet)) { $problems.Add("${id}: source sheet '$($s.sheet)' is not in sheets.json") }
    }

    # how it was located: every geometry must come from a named map or dataset
    $loc = $p.located
    if (-not $loc) { $problems.Add("${id}: no 'located' block") }
    else {
      if ($METHODS -cnotcontains $loc.method) { $problems.Add("${id}: located.method '$($loc.method)' is not one of: $($METHODS -join ', ')") }
      if (-not (Is-Number $loc.accuracy_m) -or $loc.accuracy_m -le 0) { $problems.Add("${id}: located.accuracy_m must be a number of meters") }
      if ($loc.sheet -and -not (Has $sheets $loc.sheet)) { $problems.Add("${id}: located.sheet '$($loc.sheet)' is not in sheets.json") }
      if ($NEED_SHEET -ccontains $loc.method -and -not $loc.sheet) { $problems.Add("${id}: a traced feature must name its sheet in located.sheet") }
      foreach ($c in @($loc.checked)) { if ($c -and -not (Has $sheets $c)) { $problems.Add("${id}: located.checked sheet '$c' is not in sheets.json") } }
      if ($loc.method -eq 'osm' -and @($loc.checked).Count -lt 1) { $problems.Add("${id}: OpenStreetMap geometry must list the old map(s) it was checked against in located.checked") }
      if ($loc.method -eq 'osm' -and -not $loc.osm) { $problems.Add("${id}: OpenStreetMap geometry must give the way id in located.osm") }
      if ($loc.sheet -and -not ($sources | Where-Object { $_.sheet -eq $loc.sheet })) { $problems.Add("${id}: the sheet it was traced from must also be listed in sources") }
    }
  }
  $counts[$file] = $n
}

$nym = Read-Json data\not-yet-mapped.json
$m = 0
foreach ($item in @($nym.items)) {
  $m++
  if (-not $item.name) { $problems.Add("not-yet-mapped item ${m}: no name") }
  if (-not $item.why) { $problems.Add("not-yet-mapped item ${m}: say why it can't be located yet") }
}

# every spur, branch, siding and trolley line must join the main-line network (tools/connectivity.py)
$conn = & python -I tools/connectivity.py 2>&1
if ($LASTEXITCODE -ne 0) {
  $conn | Where-Object { $_ -match 'not joined' } | ForEach-Object { $problems.Add("Not joined to a mapped line: $($_.Trim())") }
  $problems.Add('Run: python -I tools/connectivity.py --prune  (takes unjoined lines off the map and lists them in not-yet-mapped)')
}

if ($problems.Count) {
  $problems | ForEach-Object { Write-Host $_ -ForegroundColor Red }
  Write-Host "$($problems.Count) problem(s)." -ForegroundColor Red
  exit 1
}
Write-Host "Data OK: $($counts.lines) lines, $($counts.points) points, $m not yet mapped." -ForegroundColor Green
