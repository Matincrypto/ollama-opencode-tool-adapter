$ErrorActionPreference = "Stop"
$root = Split-Path $PSScriptRoot -Parent
$pidFile = Join-Path $root ".adapter.pid"
Import-DotEnv = {
    param([string]$Path)
    if (-not (Test-Path $Path)) { return }
    Get-Content $Path | ForEach-Object {
        if ($_ -match '^\s*([^#][^=]+)=(.*)$') {
            Set-Item -Path "Env:$($matches[1].Trim())" -Value $matches[2].Trim()
        }
    }
}
& $Import-DotEnv (Join-Path $root ".env")
$port = if ($env:ADAPTER_PORT) { $env:ADAPTER_PORT } else { "11435" }

if (Test-Path $pidFile) {
    $pid = Get-Content $pidFile -Raw
    $pid = $pid.Trim()
    if ($pid -match '^\d+$') {
        Stop-Process -Id ([int]$pid) -Force -ErrorAction SilentlyContinue
    }
    Remove-Item $pidFile -Force -ErrorAction SilentlyContinue
    Write-Host "Stopped adapter PID $pid"
}

Get-NetTCPConnection -LocalPort $port -ErrorAction SilentlyContinue |
    Select-Object -ExpandProperty OwningProcess -Unique |
    ForEach-Object {
        Stop-Process -Id $_ -Force -ErrorAction SilentlyContinue
        Write-Host "Stopped process on port $port (PID $_)"
    }