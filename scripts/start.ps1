$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$backend = Join-Path $root "backend"
$dist = Join-Path $root "frontend\dist"
$runDir = Join-Path $root "storage\logs"
if (-not (Test-Path (Join-Path $dist "index.html"))) { throw "Build the frontend first with scripts/build.ps1." }
if (Get-NetTCPConnection -LocalPort 8765 -State Listen -ErrorAction SilentlyContinue) { throw "Port 8765 is already in use." }
New-Item -ItemType Directory -Force $runDir | Out-Null
$api = Start-Process -FilePath (Join-Path $backend ".venv\Scripts\python.exe") -ArgumentList "-m","uvicorn","app.main:app","--host","127.0.0.1","--port","8765" -WorkingDirectory $backend -WindowStyle Hidden -PassThru
$api.Id | Set-Content -LiteralPath (Join-Path $runDir "api.pid")
$api.StartTime.Ticks | Set-Content -LiteralPath (Join-Path $runDir "api.started")
Write-Host "Local app: http://127.0.0.1:8765"