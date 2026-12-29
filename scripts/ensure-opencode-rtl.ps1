# Install Persian/Arabic RTL support for OpenCode TUI (opencode-rtl plugin).
$ErrorActionPreference = "Stop"
$root = Split-Path $PSScriptRoot -Parent
Set-Location $root

if (-not (Get-Command opencode -ErrorAction SilentlyContinue)) {
    Write-Error "OpenCode CLI not found. Install: npm install -g @opencode/cli"
}

function Test-OpenCodeRtlInLog {
    $log = Join-Path $env:USERPROFILE ".local\share\opencode\log\opencode.log"
    if (-not (Test-Path $log)) { return $false }
    $tail = Get-Content $log -Tail 80 -ErrorAction SilentlyContinue | Out-String
    return $tail -match "loading plugin.*opencode-rtl"
}

Write-Host "Removing stale plugin config..."
try { & opencode plugin remove opencode-rtl 2>&1 | Out-Host } catch { }

Write-Host "Installing plugin opencode-rtl from npm..."
& opencode plugin add opencode-rtl

$listed = & opencode plugin list 2>&1 | Out-String
if ($listed -notmatch "opencode-rtl") {
    Write-Error "npm install failed before restart. Run: opencode plugin add opencode-rtl"
}

Write-Host "Merging adapter provider + RTL options..."
& .\.venv\Scripts\python.exe (Join-Path $root "scripts\merge_opencode_config.py") `
    --model qwen2.5-coder:7b --port 11435 --rtl fa

Write-Host "Restarting OpenCode service..."
& opencode service restart 2>&1 | Out-Host
Start-Sleep -Seconds 2
try { & opencode reload 2>&1 | Out-Host } catch { }

# OpenCode 2.7 quirk: `plugin list` is often empty after service restart even when the plugin is loaded.
$listedAfter = & opencode plugin list 2>&1 | Out-String
if ($listedAfter -match "opencode-rtl") {
    Write-Host "`nInstalled plugins (CLI):" -ForegroundColor Green
    & opencode plugin list
} elseif (Test-OpenCodeRtlInLog) {
    Write-Host "`nopencode-rtl is loaded on the server (see opencode.log)." -ForegroundColor Green
    Write-Host "Ignore 'No plugins found' after service restart — known OpenCode CLI quirk." -ForegroundColor Yellow
} else {
    Write-Warning "Could not confirm opencode-rtl in CLI or recent logs. Try closing OpenCode and run again."
}

Write-Host @"

Next: close OpenCode completely, then:
  cd $root
  .\start.ps1

RTL applies mainly to chat text, not the input box on Windows Terminal.
"@ -ForegroundColor Cyan