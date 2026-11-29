$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Push-Location (Join-Path $root "frontend")
try { bun run format:check; if ($LASTEXITCODE) { exit $LASTEXITCODE }; bun run lint; if ($LASTEXITCODE) { exit $LASTEXITCODE }; bun run typecheck; if ($LASTEXITCODE) { exit $LASTEXITCODE }; bun run test; if ($LASTEXITCODE) { exit $LASTEXITCODE }; bun run build } finally { Pop-Location }