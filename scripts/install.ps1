param(
  [string]$InstallPath = (Join-Path $env:LOCALAPPDATA "Programs\OBS CapCut Bridge"),
  [switch]$AutoStart,
  [switch]$DisableAutoStart
)

$ErrorActionPreference = "Stop"
$package = $PSScriptRoot
$executable = Join-Path $package "OBS CapCut Bridge.exe"
if (-not (Test-Path $executable)) { throw "Run install.ps1 from the packaged OBS CapCut Bridge folder." }

$installRoot = [IO.Path]::GetFullPath($InstallPath)
$localPrograms = [IO.Path]::GetFullPath((Join-Path $env:LOCALAPPDATA "Programs"))
$expectedInstall = [IO.Path]::GetFullPath((Join-Path $localPrograms "OBS CapCut Bridge"))
if ($installRoot -ne $expectedInstall) {
  throw "InstallPath must be the current user's LocalAppData\Programs\OBS CapCut Bridge folder."
}
if ($installRoot -eq [IO.Path]::GetFullPath($package)) { throw "Install from a separate extracted package folder." }

New-Item -ItemType Directory -Force $installRoot | Out-Null
$existingStop = Join-Path $installRoot "scripts\stop-installed.ps1"
if (Test-Path $existingStop) { & $existingStop }
Get-ChildItem -LiteralPath $installRoot -Force | Where-Object { $_.Name -notin @(".env", "storage") } | Remove-Item -Recurse -Force
Get-ChildItem -LiteralPath $package -Force | Where-Object { $_.Name -notin @(".env", "storage") } | ForEach-Object {
  Copy-Item -LiteralPath $_.FullName -Destination $installRoot -Recurse -Force
}
New-Item -ItemType Directory -Force (Join-Path $installRoot "runtime"), (Join-Path $installRoot "storage\database"), (Join-Path $installRoot "storage\exports"), (Join-Path $installRoot "storage\logs"), (Join-Path $installRoot "storage\templates") | Out-Null
$envPath = Join-Path $installRoot ".env"
if (-not (Test-Path $envPath)) { Copy-Item (Join-Path $installRoot ".env.example") $envPath }

$startMenu = Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs\OBS CapCut Bridge"
New-Item -ItemType Directory -Force $startMenu | Out-Null
$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut((Join-Path $startMenu "OBS CapCut Bridge.lnk"))
$shortcut.TargetPath = Join-Path $env:SystemRoot "System32\WindowsPowerShell\v1.0\powershell.exe"
$shortcut.Arguments = "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$(Join-Path $installRoot 'scripts\launch-installed.ps1')`""
$shortcut.WorkingDirectory = $installRoot
$shortcut.IconLocation = Join-Path $installRoot "OBS CapCut Bridge.exe"
$shortcut.Save()

if ($AutoStart) { & (Join-Path $installRoot "scripts\set-autostart.ps1") -Enable }
if ($DisableAutoStart) { & (Join-Path $installRoot "scripts\set-autostart.ps1") -Disable }

Write-Host "Installed for the current user: $installRoot"
Write-Host "User data and .env are kept under this folder; upgrades preserve both."
Write-Host "Open OBS > Docks > Custom Browser Docks and use http://127.0.0.1:8765/dock."
if ($AutoStart) { Write-Host "Login startup enabled." } else { Write-Host "Login startup is off. Re-run with -AutoStart to enable it." }
