$ErrorActionPreference = "Continue"
$root = Split-Path -Parent $PSScriptRoot
$envFile = Join-Path $root ".env"
$packageExe = Join-Path $root "OBS CapCut Bridge.exe"
$installed = Test-Path $packageExe

function Write-Check([string]$Name, [string]$State, [string]$Detail = "") {
  $color = switch ($State) { "OK" { "Green" } "WARN" { "Yellow" } default { "Red" } }
  $line = if ($Detail) { "{0,-24} {1,-5} {2}" -f $Name, $State, $Detail } else { "{0,-24} {1}" -f $Name, $State }
  Write-Host $line -ForegroundColor $color
}

function Get-DotEnvValue([string]$Name) {
  if (-not (Test-Path $envFile)) { return $null }
  $entry = Get-Content -LiteralPath $envFile | Where-Object { $_ -match "^\s*$([regex]::Escape($Name))\s*=" } | Select-Object -Last 1
  if ($entry -match "=\s*(.*)$") { return $Matches[1].Trim().Trim('"').Trim("'") }
  return $null
}

Write-Host "OBS CapCut Bridge doctor"
if ($installed) {
  Write-Check "App mode" "OK" "packaged: $root"
} else {
  Write-Check "App mode" "WARN" "source checkout: $root"
  foreach ($name in @("python", "uv", "bun")) {
    $command = Get-Command $name -ErrorAction SilentlyContinue
    if ($command) { Write-Check $name "OK" $command.Source } else { Write-Check $name "WARN" "not on PATH" }
  }
  if (Test-Path (Join-Path $root "backend\.venv\Scripts\python.exe")) {
    Write-Check "Backend environment" "OK" "backend/.venv found"
  } else {
    Write-Check "Backend environment" "WARN" "run scripts/setup.ps1"
  }
}

if (Test-Path $envFile) { Write-Check "App configuration" "OK" ".env found (values hidden)" }
else { Write-Check "App configuration" "WARN" ".env missing; packaged install creates it from .env.example" }

$dataRoot = Join-Path $root "storage"
try {
  New-Item -ItemType Directory -Force $dataRoot | Out-Null
  $probe = Join-Path $dataRoot (".doctor-" + [guid]::NewGuid().ToString("N"))
  [IO.File]::WriteAllText($probe, "ok")
  Remove-Item -LiteralPath $probe -Force
  Write-Check "User data storage" "OK" $dataRoot
} catch {
  Write-Check "User data storage" "FAIL" $_.Exception.Message
}

$port = 8765
$configuredPort = Get-DotEnvValue "OCCB_PORT"
if ($configuredPort -match '^\d{1,5}$') { $port = [int]$configuredPort }
try {
  $health = Invoke-RestMethod -TimeoutSec 2 "http://127.0.0.1:$port/api/v1/health"
  if ($health.status -eq "ok") { Write-Check "Local API" "OK" "http://127.0.0.1:$port" }
  else { Write-Check "Local API" "WARN" "health endpoint returned an unexpected response" }
} catch {
  Write-Check "Local API" "WARN" "not responding on 127.0.0.1:$port; start the app first"
}

$obsCandidates = @(
  (Join-Path $env:ProgramFiles "obs-studio\bin\64bit\obs64.exe"),
  (Join-Path ${env:ProgramFiles(x86)} "obs-studio\bin\64bit\obs64.exe"),
  (Join-Path $env:LOCALAPPDATA "Programs\obs-studio\bin\64bit\obs64.exe")
) | Where-Object { $_ -and (Test-Path $_) }
if ($obsCandidates) { Write-Check "OBS Studio" "OK" $obsCandidates[0] }
else { Write-Check "OBS Studio" "WARN" "not detected in common install folders" }

$obsConfig = Join-Path $env:APPDATA "obs-studio\plugin_config\obs-websocket\config.json"
if (Test-Path $obsConfig) {
  try {
    $ws = Get-Content -Raw -LiteralPath $obsConfig | ConvertFrom-Json
    if ($ws.server_enabled) { Write-Check "OBS WebSocket" "OK" "enabled on port $($ws.server_port); password not shown" }
    else { Write-Check "OBS WebSocket" "WARN" "disabled in OBS; enable it in Tools > WebSocket Server Settings" }
  } catch { Write-Check "OBS WebSocket" "WARN" "config exists but could not be parsed" }
} else { Write-Check "OBS WebSocket" "WARN" "open OBS once, then enable its WebSocket server" }

$capcutExe = Get-DotEnvValue "OCCB_CAPCUT_EXE"
if (-not $capcutExe) { $capcutExe = $env:OCCB_CAPCUT_EXE }
$capcutCandidates = @(
  $capcutExe,
  (Join-Path $env:LOCALAPPDATA "Programs\CapCut\Apps\CapCut.exe"),
  (Join-Path $env:LOCALAPPDATA "CapCut\Apps\CapCut.exe"),
  (Join-Path $env:ProgramFiles "CapCut\Apps\CapCut.exe")
) | Where-Object { $_ -and (Test-Path $_ -PathType Leaf) }
if ($capcutCandidates) { Write-Check "CapCut" "OK" $capcutCandidates[0] }
else { Write-Check "CapCut" "WARN" "not found; set OCCB_CAPCUT_EXE in .env if installed elsewhere" }

foreach ($name in @("ffmpeg", "ffprobe")) {
  $command = Get-Command $name -ErrorAction SilentlyContinue
  if ($command) { Write-Check $name "OK" $command.Source }
  else { Write-Check $name "WARN" "not on PATH; media probing/export verification may be limited" }
}

Write-Host "OBS dock URL: http://127.0.0.1:$port/dock"
Write-Host "OBS > Docks > Custom Browser Docks: name it 'OBS CapCut Bridge' and paste the URL above."
Write-Host "Logs: $dataRoot\logs (never paste app-error.log publicly without checking for private paths)."
