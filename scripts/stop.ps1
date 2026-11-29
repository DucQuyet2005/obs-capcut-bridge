$root = Split-Path -Parent $PSScriptRoot
$runDir = Join-Path $root "storage\logs"
foreach ($name in @("api", "web")) {
  $pidFile = Join-Path $runDir "$name.pid"
  $startFile = Join-Path $runDir "$name.started"
  if ((Test-Path $pidFile) -and (Test-Path $startFile)) {
    $processId = [int](Get-Content -Raw $pidFile)
    $expectedStart = [long](Get-Content -Raw $startFile)
    $proc = Get-Process -Id $processId -ErrorAction SilentlyContinue
    $expectedName = if ($name -eq "api") { "python" } else { "node" }
    if ($proc -and $proc.ProcessName -eq $expectedName -and $proc.StartTime.Ticks -eq $expectedStart) {
      Stop-Process -Id $processId -Force
      Write-Host "Stopped $name process $processId"
    }
  }
  Remove-Item -LiteralPath $pidFile,$startFile -Force -ErrorAction SilentlyContinue
}