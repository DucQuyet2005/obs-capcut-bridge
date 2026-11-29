$ErrorActionPreference = "Continue"
Write-Host "OBS CapCut Bridge environment check"
foreach ($name in @("git", "python", "py", "uv", "bun", "node", "ffmpeg", "ffprobe")) {
  $cmd = Get-Command $name -ErrorAction SilentlyContinue
  if ($cmd) { Write-Host ("{0}: {1}" -f $name, $cmd.Source) } else { Write-Host ("{0}: not found on PATH" -f $name) }
}
if (Get-Command python -ErrorAction SilentlyContinue) { python -m uv --version 2>$null }
py -0p 2>$null
$obs = "C:\Program Files\obs-studio\bin\64bit\obs64.exe"
if (Test-Path $obs) { Write-Host "OBS: $obs" } else { Write-Host "OBS: not detected" }
$capcutPaths = @("$env:LOCALAPPDATA\Programs\CapCut\CapCut.exe", "C:\Program Files\CapCut\Apps\CapCut.exe")
if ($capcutPaths | Where-Object { Test-Path $_ }) { Write-Host "CapCut: detected" } else { Write-Host "CapCut: not detected in common locations" }