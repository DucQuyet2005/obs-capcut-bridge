$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$backend = Join-Path $root "backend"
$frontend = Join-Path $root "frontend"
$runDir = Join-Path $root "storage\logs"
foreach ($port in @(8765, 5173)) {
  if (Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue) { throw "Port $port is already in use; stop the existing project process first." }
}
New-Item -ItemType Directory -Force $runDir | Out-Null
$api = Start-Process -FilePath (Join-Path $backend ".venv\Scripts\python.exe") -ArgumentList "-m","uvicorn","app.main:app","--host","127.0.0.1","--port","8765" -WorkingDirectory $backend -WindowStyle Hidden -PassThru
$webLauncher = Start-Process -FilePath "bun" -ArgumentList "run","dev" -WorkingDirectory $frontend -WindowStyle Hidden -PassThru
$listener = $null
for ($attempt = 0; $attempt -lt 20 -and -not $listener; $attempt++) {
  Start-Sleep -Milliseconds 500
  $listener = Get-NetTCPConnection -LocalPort 5173 -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
}
if (-not $listener) { Stop-Process -Id $api.Id,$webLauncher.Id -Force -ErrorAction SilentlyContinue; throw "Frontend did not start listening on port 5173." }
$api.Id | Set-Content -LiteralPath (Join-Path $runDir "api.pid")
$api.StartTime.Ticks | Set-Content -LiteralPath (Join-Path $runDir "api.started")
$listener.OwningProcess | Set-Content -LiteralPath (Join-Path $runDir "web.pid")
(Get-Process -Id $listener.OwningProcess).StartTime.Ticks | Set-Content -LiteralPath (Join-Path $runDir "web.started")
Write-Host "Backend: http://127.0.0.1:8765/docs | Frontend: http://127.0.0.1:5173"