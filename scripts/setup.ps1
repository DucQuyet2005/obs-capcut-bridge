$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Push-Location (Join-Path $root "backend")
try {
  if (Get-Command uv -ErrorAction SilentlyContinue) { uv sync --extra dev --extra obs } else { python -m uv sync --extra dev --extra obs }
  if ($LASTEXITCODE) { throw "Backend environment setup failed." }
} finally { Pop-Location }
Push-Location (Join-Path $root "frontend")
try { bun install; if ($LASTEXITCODE) { throw "Frontend dependency installation failed." } } finally { Pop-Location }
Write-Host "Setup complete. OBS WebSocket client installed; CapCut automation and OpenCV extras are optional and not installed."