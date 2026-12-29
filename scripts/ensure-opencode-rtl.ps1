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
    $tail = Get-Content $log -Tail 120 -ErrorAction SilentlyContinue | Out-String
    return $tail -match "loading plugin.*opencode-rtl"
}

function Test-OpenCodeRtlConfigured {
    $cfg = Join-Path $env:USERPROFILE ".config\opencode\opencode.json"
    if (-not (Test-Path $cfg)) { return $false }
    return (Get-Content $cfg -Raw) -match "opencode-rtl"
}

function Test-OpenCodeRtlCached {
    $npmRoot = Join-Path $env:USERPROFILE ".cache\opencode\npm"
    if (-not (Test-Path $npmRoot)) { return $false }
    return [bool](Get-ChildItem -Path $npmRoot -Recurse -Filter "opencode-rtl" -Directory -ErrorAction SilentlyContinue | Select-Object -First 1)
}

Write-Host "Removing stale plugin config..."
try { & opencode plugin remove opencode-rtl 2>&1 | Out-Host } catch { }

Write-Host "Installing plugin opencode-rtl from npm..."
$addOut = & opencode plugin add opencode-rtl 2>&1 | Out-String
Write-Host $addOut

$addOk = $addOut -match "installed and added"
$configOk = Test-OpenCodeRtlConfigured
$cacheOk = Test-OpenCodeRtlCached

if (-not ($addOk -or ($configOk -and $cacheOk))) {
    Write-Error "opencode-rtl not installed. Check internet/npm, then run: opencode plugin add opencode-rtl"
}

Write-Host "Plugin on disk: config=$configOk cache=$cacheOk" -ForegroundColor Green

Write-Host "Merging adapter provider + RTL options..."
& .\.venv\Scripts\python.exe (Join-Path $root "scripts\merge_opencode_config.py") `
    --model qwen2.5-coder:7b --port 11435 --rtl fa

Write-Host "Restarting OpenCode service..."
& opencode service restart 2>&1 | Out-Host
Start-Sleep -Seconds 3
try { & opencode reload 2>&1 | Out-Host } catch { }

$listedAfter = & opencode plugin list 2>&1 | Out-String
if ($listedAfter -match "opencode-rtl") {
    Write-Host "`nplugin list:" -ForegroundColor Green
    & opencode plugin list
} elseif (Test-OpenCodeRtlInLog) {
    Write-Host "`nOK: opencode-rtl loaded on server (opencode.log)." -ForegroundColor Green
} else {
    Write-Host "`nSetup finished; plugin may still load when OpenCode starts." -ForegroundColor Yellow
}

Write-Host @"

`opencode plugin list` is unreliable on OpenCode 2.7 — ignore 'No plugins found'.

Close OpenCode, then:
  cd $root
  .\start.ps1 -Project "C:\Users\WALLEX\Desktop\QC code\qc"
"@ -ForegroundColor Cyan