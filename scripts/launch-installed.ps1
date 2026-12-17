$ErrorActionPreference = "Stop"
$installRoot = Split-Path -Parent $PSScriptRoot
$runtime = Join-Path $installRoot "runtime"
$data = Join-Path $installRoot "storage"
$exe = Join-Path $installRoot "OBS CapCut Bridge.exe"
$pidFile = Join-Path $data "logs\app.pid"
$startFile = Join-Path $data "logs\app.started"
$stdout = Join-Path $data "logs\app.log"
$stderr = Join-Path $data "logs\app-error.log"

if (-not (Test-Path $exe)) { throw "The packaged app executable is missing: $exe" }
New-Item -ItemType Directory -Force $runtime, (Join-Path $data "logs"), (Join-Path $data "database"), (Join-Path $data "exports"), (Join-Path $data "templates") | Out-Null

$port = 8765
$envFile = Join-Path $installRoot ".env"
if (Test-Path $envFile) {
  $portLine = Get-Content $envFile | Where-Object { $_ -match '^\s*OCCB_PORT\s*=' } | Select-Object -Last 1
  if ($portLine -match '=\s*(\d+)') { $port = [int]$Matches[1] }
}
if ((Test-Path $pidFile) -and (Test-Path $startFile)) {
  $oldId = [int](Get-Content -Raw $pidFile)
  $oldStart = [long](Get-Content -Raw $startFile)
  $oldProcess = Get-Process -Id $oldId -ErrorAction SilentlyContinue
  if ($oldProcess -and $oldProcess.StartTime.Ticks -eq $oldStart) {
    # The tracked process is alive; it may still be starting (autostart plus a manual
    # launch). Wait for it instead of starting a second instance.
    for ($wait = 0; $wait -lt 30; $wait++) {
      try {
        Invoke-RestMethod -TimeoutSec 2 "http://127.0.0.1:$port/api/v1/health" | Out-Null
        Write-Host "OBS CapCut Bridge is already running on port $port."
        exit 0
      } catch { Start-Sleep -Seconds 1 }
    }
    throw "OBS CapCut Bridge process $oldId is running but not healthy. Run scripts/stop-installed.ps1 and retry."
  }
}

$listener = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
if ($listener) { throw "Port $port is occupied by another process. Check scripts/doctor.ps1 before starting." }
# Keep the previous run's logs: Start-Process truncates the redirect targets.
foreach ($log in $stdout, $stderr) { if (Test-Path $log) { Move-Item -LiteralPath $log -Destination "$log.1" -Force -ErrorAction SilentlyContinue } }
$process = Start-Process -FilePath $exe -WorkingDirectory $runtime -WindowStyle Hidden -PassThru -RedirectStandardOutput $stdout -RedirectStandardError $stderr
$process.Id | Set-Content -LiteralPath $pidFile
$process.StartTime.Ticks | Set-Content -LiteralPath $startFile

for ($attempt = 0; $attempt -lt 30; $attempt++) {
  Start-Sleep -Seconds 1
  $process.Refresh()
  if ($process.HasExited) { throw "App exited during startup. Review $stderr and $stdout." }
  try {
    Invoke-RestMethod -TimeoutSec 2 "http://127.0.0.1:$port/api/v1/health" | Out-Null
    Write-Host "OBS CapCut Bridge is running at http://127.0.0.1:$port/dock"
    exit 0
  } catch { }
}
throw "App did not become healthy within 30 seconds. Review $stderr and $stdout."
