$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

if (-not (Test-Path ".venv")) {
    python -m venv .venv
}

& .\.venv\Scripts\Activate.ps1
pip install -q -r requirements.txt

$envFile = Join-Path $PSScriptRoot ".env"
if (Test-Path $envFile) {
    Get-Content $envFile | ForEach-Object {
        if ($_ -match '^\s*([^#][^=]+)=(.*)$') {
            $name = $matches[1].Trim()
            $value = $matches[2].Trim()
            Set-Item -Path "Env:$name" -Value $value
        }
    }
}

$adapterHost = if ($env:ADAPTER_HOST) { $env:ADAPTER_HOST } else { "127.0.0.1" }
$port = if ($env:ADAPTER_PORT) { $env:ADAPTER_PORT } else { "11435" }

$ollamaUrl = if ($env:OLLAMA_BASE_URL) { $env:OLLAMA_BASE_URL } else { "http://127.0.0.1:11434" }
Write-Host "Starting adapter on http://${adapterHost}:${port} (Ollama: $ollamaUrl)"
python -m uvicorn app.main:app --host $adapterHost --port $port

