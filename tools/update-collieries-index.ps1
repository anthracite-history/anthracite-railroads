# Rebuilds data\collieries-index.json from the anthracite-collieries site next to this folder.
# Run it after adding collieries there, so their ids can be used in "collieries served".
#   powershell -ExecutionPolicy Bypass -File tools\update-collieries-index.ps1
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$src = Join-Path (Split-Path $root -Parent) 'anthracite-collieries\data\collieries.geojson'
if (-not (Test-Path $src)) { Write-Host "Can't find $src" -ForegroundColor Red; exit 1 }

$geo = Get-Content $src -Raw -Encoding UTF8 | ConvertFrom-Json
$list = [ordered]@{}
foreach ($f in ($geo.features | Sort-Object { $_.properties.id })) {
  $list[$f.properties.id] = [ordered]@{
    name = $f.properties.name
    lon  = $f.geometry.coordinates[0]
    lat  = $f.geometry.coordinates[1]
  }
}
$out = [ordered]@{
  about      = "Snapshot of colliery ids and names from the anthracite-collieries site, used to check and label 'collieries served'. Rebuild with tools/update-collieries-index.ps1."
  updated    = (Get-Date -Format 'yyyy-MM-dd')
  collieries = $list
}
$json = $out | ConvertTo-Json -Depth 5
[IO.File]::WriteAllText((Join-Path $root 'data\collieries-index.json'), $json, (New-Object Text.UTF8Encoding($false)))
Write-Host "Wrote $($list.Count) collieries." -ForegroundColor Green
