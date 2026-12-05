$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Push-Location (Join-Path $root "backend")
try {
  if (Get-Command uv -ErrorAction SilentlyContinue) { uv sync --extra dev --extra obs --extra capcut } else { python -m uv sync --extra dev --extra obs --extra capcut }
  if ($LASTEXITCODE) { throw "Backend environment setup failed." }
} finally { Pop-Location }
Push-Location (Join-Path $root "frontend")
try { bun install; if ($LASTEXITCODE) { throw "Frontend dependency installation failed." } } finally { Pop-Location }
Write-Host "Setup complete. OBS WebSocket and CapCut UI automation extras installed; OpenCV remains optional."
