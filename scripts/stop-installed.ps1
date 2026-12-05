$ErrorActionPreference = "Stop"
$installRoot = Split-Path -Parent $PSScriptRoot
$data = Join-Path $installRoot "storage"
$pidFile = Join-Path $data "logs\app.pid"
$startFile = Join-Path $data "logs\app.started"
if (-not (Test-Path $pidFile) -or -not (Test-Path $startFile)) { Write-Host "No tracked app process is running."; exit 0 }

$processId = [int](Get-Content -Raw $pidFile)
$expectedStart = [long](Get-Content -Raw $startFile)
$process = Get-Process -Id $processId -ErrorAction SilentlyContinue
if ($process -and $process.ProcessName -eq "OBS CapCut Bridge" -and $process.StartTime.Ticks -eq $expectedStart) {
  Stop-Process -Id $processId
  Write-Host "Stopped OBS CapCut Bridge process $processId."
} else {
  Write-Host "The recorded process is no longer the installed app. It was not stopped."
}
Remove-Item -LiteralPath $pidFile, $startFile -Force -ErrorAction SilentlyContinue
