param(
  [string]$InstallPath = $PSScriptRoot,
  [switch]$RemoveUserData
)

$ErrorActionPreference = "Stop"
$installRoot = [IO.Path]::GetFullPath($InstallPath)
$localPrograms = [IO.Path]::GetFullPath((Join-Path $env:LOCALAPPDATA "Programs"))
$expectedInstall = [IO.Path]::GetFullPath((Join-Path $localPrograms "OBS CapCut Bridge"))
if ($installRoot -ne $expectedInstall -or -not (Test-Path (Join-Path $installRoot "OBS CapCut Bridge.exe"))) {
  throw "The selected folder does not contain an OBS CapCut Bridge installation."
}

$stopScript = Join-Path $installRoot "scripts\stop-installed.ps1"
if (Test-Path $stopScript) { & $stopScript }
$startMenu = Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs\OBS CapCut Bridge"
$startupLink = Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs\Startup\OBS CapCut Bridge.lnk"
Remove-Item -LiteralPath $startMenu, $startupLink -Recurse -Force -ErrorAction SilentlyContinue

if ($RemoveUserData) {
  Remove-Item -LiteralPath (Join-Path $installRoot "storage"), (Join-Path $installRoot ".env") -Recurse -Force -ErrorAction SilentlyContinue
  Remove-Item -LiteralPath $installRoot -Recurse -Force
  Write-Host "Application and user data removed."
} else {
  Get-ChildItem -LiteralPath $installRoot -Force | Where-Object { $_.Name -notin @(".env", "storage") } | Remove-Item -Recurse -Force
  Write-Host "Application removed. User data was preserved at $installRoot (including .env and storage)."
}
