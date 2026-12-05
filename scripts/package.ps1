$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$frontend = Join-Path $root "frontend"
$backend = Join-Path $root "backend"
$venvPython = Join-Path $backend ".venv\Scripts\python.exe"
$pyinstaller = Join-Path $backend ".venv\Scripts\pyinstaller.exe"
$distRoot = Join-Path $root "dist\package-build"
$package = Join-Path $root "dist\OBS CapCut Bridge"
$dist = [IO.Path]::GetFullPath((Join-Path $root "dist"))
foreach ($target in @($distRoot, $package)) {
  $fullTarget = [IO.Path]::GetFullPath($target)
  if (-not $fullTarget.StartsWith($dist + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase)) {
    throw "Refusing to clean a package path outside the repository dist folder: $fullTarget"
  }
}

if (-not (Test-Path $venvPython) -or -not (Test-Path $pyinstaller)) {
  throw "Backend environment not found. Run scripts/setup.ps1 first."
}

Push-Location $frontend
try {
  if (Get-Command bun -ErrorAction SilentlyContinue) { bun run build }
  elseif (Get-Command npm -ErrorAction SilentlyContinue) { npm run build }
  else { throw "Install Bun or Node.js/npm to build the frontend bundle." }
  if ($LASTEXITCODE) { throw "Frontend build failed." }
} finally { Pop-Location }

if (-not (Test-Path $dist)) { New-Item -ItemType Directory -Force $dist | Out-Null }
if (Test-Path $distRoot) { Remove-Item -LiteralPath $distRoot -Recurse -Force }
New-Item -ItemType Directory -Force $distRoot | Out-Null
& $pyinstaller --noconfirm --clean --distpath $distRoot --workpath (Join-Path $root "storage\build\pyinstaller") (Join-Path $root "packaging\obs_capcut_bridge.spec")
if ($LASTEXITCODE) { throw "PyInstaller packaging failed." }

if (Test-Path $package) { Remove-Item -LiteralPath $package -Recurse -Force }
Move-Item -LiteralPath (Join-Path $distRoot "OBS CapCut Bridge") -Destination $package
New-Item -ItemType Directory -Force (Join-Path $package "scripts") | Out-Null
Copy-Item (Join-Path $PSScriptRoot "launch-installed.ps1") (Join-Path $package "scripts")
Copy-Item (Join-Path $PSScriptRoot "stop-installed.ps1") (Join-Path $package "scripts")
Copy-Item (Join-Path $PSScriptRoot "set-autostart.ps1") (Join-Path $package "scripts")
Copy-Item (Join-Path $PSScriptRoot "doctor.ps1") (Join-Path $package "scripts")
Copy-Item (Join-Path $root ".env.example") (Join-Path $package ".env.example")
Copy-Item (Join-Path $PSScriptRoot "install.ps1") $package
Copy-Item (Join-Path $PSScriptRoot "uninstall.ps1") $package
Copy-Item (Join-Path $root "docs\INSTALL_WINDOWS.md") (Join-Path $package "README.md")
Write-Host "Package created: $package"
