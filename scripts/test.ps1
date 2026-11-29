$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Push-Location (Join-Path $root "backend")
try { & .\.venv\Scripts\python.exe -m ruff check app tests alembic; if ($LASTEXITCODE) { exit $LASTEXITCODE }; & .\.venv\Scripts\python.exe -m pytest } finally { Pop-Location }