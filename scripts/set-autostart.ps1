param(
  [Parameter(Mandatory = $true, ParameterSetName = "Enable")][switch]$Enable,
  [Parameter(Mandatory = $true, ParameterSetName = "Disable")][switch]$Disable,
  [string]$InstallPath = (Split-Path -Parent $PSScriptRoot)
)

$ErrorActionPreference = "Stop"
$installRoot = [IO.Path]::GetFullPath($InstallPath)
$expectedRoot = [IO.Path]::GetFullPath((Join-Path $env:LOCALAPPDATA "Programs\OBS CapCut Bridge"))
if ($installRoot -ne $expectedRoot -or -not (Test-Path (Join-Path $installRoot "scripts\launch-installed.ps1"))) {
  throw "InstallPath is not the current user's OBS CapCut Bridge installation."
}

$startupLink = Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs\Startup\OBS CapCut Bridge.lnk"
if ($Disable) {
  Remove-Item -LiteralPath $startupLink -Force -ErrorAction SilentlyContinue
  Write-Host "Login startup disabled."
  exit 0
}

$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut($startupLink)
$shortcut.TargetPath = Join-Path $env:SystemRoot "System32\WindowsPowerShell\v1.0\powershell.exe"
$shortcut.Arguments = "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$(Join-Path $installRoot 'scripts\launch-installed.ps1')`""
$shortcut.WorkingDirectory = $installRoot
$shortcut.IconLocation = Join-Path $installRoot "OBS CapCut Bridge.exe"
$shortcut.Save()
Write-Host "Login startup enabled for the current user."
