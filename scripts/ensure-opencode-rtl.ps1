# Install Persian/Arabic RTL support for OpenCode TUI (opencode-rtl plugin).
$ErrorActionPreference = "Stop"
$root = Split-Path $PSScriptRoot -Parent
Set-Location $root

if (-not (Get-Command opencode -ErrorAction SilentlyContinue)) {
    Write-Error "OpenCode CLI not found. Install: npm install -g @opencode/cli"
}

Write-Host "Merging opencode.json (provider + rtl)..."
& .\.venv\Scripts\python.exe (Join-Path $root "scripts\merge_opencode_config.py") `
    --model qwen2.5-coder:7b --port 11435 --rtl fa

Write-Host "Installing plugin opencode-rtl..."
& opencode plugin add opencode-rtl

Write-Host "Restarting OpenCode background service..."
& opencode service restart
try { & opencode reload } catch { }

Write-Host "`nInstalled plugins:"
& opencode plugin list

Write-Host @"

Close any open OpenCode window and run again:
  cd $root
  .\start.ps1

Note: RTL improves chat message bidi; the input box may still look LTR on Windows Terminal.
"@ -ForegroundColor Cyan