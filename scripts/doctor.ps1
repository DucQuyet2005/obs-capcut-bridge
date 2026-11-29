$ErrorActionPreference = "Continue"
Write-Host "OBS CapCut Bridge environment check"
foreach ($name in @("git", "python", "py", "uv", "bun", "node", "ffmpeg", "ffprobe")) {
  $cmd = Get-Command $name -ErrorAction SilentlyContinue
  if ($cmd) { Write-Host ("{0}: {1}" -f $name, $cmd.Source) } else { Write-Host ("{0}: not found on PATH" -f $name) }
}
if (Get-Command python -ErrorAction SilentlyContinue) { python -m uv --version 2>$null }
py -0p 2>$null
$obs = "C:\Program Files\obs-studio\bin\64bit\obs64.exe"
if (Test-Path $obs) { Write-Host "OBS: $obs" } else { Write-Host "OBS: not detected" }
$capcutPaths = @("$env:LOCALAPPDATA\Programs\CapCut\CapCut.exe", "C:\Program Files\CapCut\Apps\CapCut.exe")
if ($capcutPaths | Where-Object { Test-Path $_ }) { Write-Host "CapCut: detected" } else { Write-Host "CapCut: not detected in common locations" }
$obsWs = Join-Path $env:APPDATA "obs-studio\plugin_config\obs-websocket\config.json"
if (Test-Path $obsWs) {
  $cfg = Get-Content -Raw $obsWs | ConvertFrom-Json
  Write-Host ("OBS WebSocket server: enabled={0} port={1} auth_required={2}" -f $cfg.server_enabled, $cfg.server_port, $cfg.auth_required)
  if (-not $cfg.server_enabled) { Write-Host "  -> Enable it in OBS: Tools > WebSocket Server Settings, then set OCCB_OBS_PASSWORD in .env" }
} else { Write-Host "OBS WebSocket config: not found (open OBS once)" }
