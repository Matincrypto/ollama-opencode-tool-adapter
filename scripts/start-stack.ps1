# Start Ollama (if needed) + this adapter. Run from repo root or scripts/.
$ErrorActionPreference = "Stop"
$root = Split-Path $PSScriptRoot -Parent
Set-Location $root

function Import-DotEnv {
    param([string]$Path)
    if (-not (Test-Path $Path)) { return }
    Get-Content $Path | ForEach-Object {
        if ($_ -match '^\s*([^#][^=]+)=(.*)$') {
            $name = $matches[1].Trim()
            $value = $matches[2].Trim()
            Set-Item -Path "Env:$name" -Value $value
        }
    }
}

Import-DotEnv (Join-Path $root ".env")
$ollamaUrl = if ($env:OLLAMA_BASE_URL) { $env:OLLAMA_BASE_URL } else { "http://127.0.0.1:11434" }
$adapterHost = if ($env:ADAPTER_HOST) { $env:ADAPTER_HOST } else { "127.0.0.1" }
$port = if ($env:ADAPTER_PORT) { $env:ADAPTER_PORT } else { "11435" }
$healthUrl = "http://${adapterHost}:${port}/health"

if (-not (Test-Path ".venv\Scripts\python.exe")) {
    Write-Error "Python venv missing. Run .\setup.ps1 first."
}

function Test-OllamaUp {
    try {
        Invoke-RestMethod -Uri "$ollamaUrl/api/tags" -TimeoutSec 5 | Out-Null
        return $true
    } catch {
        return $false
    }
}

if (-not (Test-OllamaUp)) {
    $ollamaCmd = Get-Command ollama -ErrorAction SilentlyContinue
    if (-not $ollamaCmd) {
        Write-Error "Ollama is not reachable at $ollamaUrl and 'ollama' is not on PATH. Start Ollama Desktop or install from https://ollama.com"
    }
    Write-Host "Starting ollama serve..."
    Start-Process -FilePath $ollamaCmd.Source -ArgumentList "serve" -WindowStyle Hidden
    $deadline = (Get-Date).AddSeconds(45)
    while ((Get-Date) -lt $deadline) {
        if (Test-OllamaUp) { break }
        Start-Sleep -Seconds 2
    }
    if (-not (Test-OllamaUp)) {
        Write-Error "Ollama did not become ready at $ollamaUrl"
    }
}

try {
    Invoke-RestMethod -Uri $healthUrl -TimeoutSec 2 | Out-Null
    Write-Host "Adapter already listening at $healthUrl"
    exit 0
} catch {
    # continue to start
}

$pidFile = Join-Path $root ".adapter.pid"
$logOut = Join-Path $root "adapter.log"
$logErr = Join-Path $root "adapter.err.log"
$python = Join-Path $root ".venv\Scripts\python.exe"

Write-Host "Starting adapter on http://${adapterHost}:${port} ..."
$proc = Start-Process -FilePath $python -ArgumentList @(
    "-m", "uvicorn", "app.main:app",
    "--host", $adapterHost,
    "--port", $port
) -WorkingDirectory $root -PassThru -RedirectStandardOutput $logOut -RedirectStandardError $logErr -WindowStyle Hidden

$proc.Id | Set-Content -Path $pidFile -Encoding ascii

$deadline = (Get-Date).AddSeconds(30)
while ((Get-Date) -lt $deadline) {
    try {
        Invoke-RestMethod -Uri $healthUrl -TimeoutSec 2 | Out-Null
        Write-Host "Adapter is up: $healthUrl (PID $($proc.Id), logs: $logOut, $logErr)"
        $model = if ($env:DEFAULT_MODEL) { $env:DEFAULT_MODEL } else { "qwen2.5-coder:7b" }
        $warmup = @{
            model    = $model
            stream   = $false
            messages = @(@{ role = "user"; content = "." })
        } | ConvertTo-Json -Depth 5
        try {
            Invoke-RestMethod -Method Post `
                -Uri "http://${adapterHost}:${port}/v1/chat/completions" `
                -ContentType "application/json" -Body $warmup -TimeoutSec 180 | Out-Null
            Write-Host "Model warmed up (OLLAMA_KEEP_ALIVE from .env keeps weights loaded)"
        } catch {
            Write-Host "Model warmup skipped: $($_.Exception.Message)" -ForegroundColor Yellow
        }
        Write-Host "OpenCode: opencode <your-project-folder>"
        exit 0
    } catch {
        Start-Sleep -Seconds 1
    }
}
Write-Error "Adapter failed to start. See $logOut and $logErr"