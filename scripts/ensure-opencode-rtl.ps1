# Install Persian/Arabic RTL support for OpenCode TUI (opencode-rtl plugin).
$ErrorActionPreference = "Stop"
$root = Split-Path $PSScriptRoot -Parent
Set-Location $root

if (-not (Get-Command opencode -ErrorAction SilentlyContinue)) {
    Write-Error "OpenCode CLI not found. Install: npm install -g @opencode/cli"
}

Write-Host "Removing stale plugin config (so npm install actually runs)..."
try { & opencode plugin remove opencode-rtl 2>&1 | Out-Host } catch { }

Write-Host "Installing plugin opencode-rtl from npm..."
& opencode plugin add opencode-rtl

Write-Host "Merging adapter provider + RTL options into opencode.json..."
& .\.venv\Scripts\python.exe (Join-Path $root "scripts\merge_opencode_config.py") `
    --model qwen2.5-coder:7b --port 11435 --rtl fa

Write-Host "Restarting OpenCode background service..."
& opencode service restart
try { & opencode reload 2>&1 | Out-Host } catch { }

Write-Host "`nInstalled plugins:"
& opencode plugin list

if ((& opencode plugin list 2>&1 | Out-String) -notmatch "opencode-rtl") {
    Write-Error "opencode-rtl still not installed. Check network/npm and opencode.log"
}

Write-Host @"

OK. Close OpenCode completely, then:
  cd $root
  .\start.ps1

Note: RTL targets chat text; the input line may stay LTR on Windows Terminal.
"@ -ForegroundColor Green