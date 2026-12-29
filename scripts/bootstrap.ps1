# Shared bootstrap: venv, Ollama model, .env, OpenCode config, adapter stack.
param(
    [string]$Model = "qwen2.5-coder:7b",
    [int]$Port = 11435,
    [string]$ProjectPath = "",
    [switch]$Interactive,
    [switch]$LaunchOpenCode,
    [switch]$SkipModelPull,
    [switch]$EnableRtl
)

$ErrorActionPreference = "Stop"
if (-not $PSScriptRoot) { $PSScriptRoot = Split-Path -Parent $MyInvocation.MyCommand.Path }
$RepoRoot = Split-Path $PSScriptRoot -Parent
Set-Location $RepoRoot

function Write-Step($msg) { Write-Host "`n==> $msg" -ForegroundColor Cyan }

function Test-Command($name) {
    return $null -ne (Get-Command $name -ErrorAction SilentlyContinue)
}

function Test-OllamaApi {
    param([string]$Base = "http://127.0.0.1:11434")
    try {
        Invoke-RestMethod -Uri "$Base/api/tags" -TimeoutSec 5 | Out-Null
        return $true
    } catch { return $false }
}

function Test-ModelPresent {
    param([string]$ModelId, [string]$Base = "http://127.0.0.1:11434")
    try {
        $tags = Invoke-RestMethod -Uri "$Base/api/tags" -TimeoutSec 10
        foreach ($m in $tags.models) {
            if ($m.name -eq $ModelId) { return $true }
        }
    } catch { }
    return $false
}

function Ensure-Python {
    if (-not (Test-Command python)) {
        Write-Error "Python 3.10+ not found. Install from https://www.python.org/downloads/"
    }
    $version = python -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"
    $parts = $version.Split(".")
    if ([int]$parts[0] -lt 3 -or ([int]$parts[0] -eq 3 -and [int]$parts[1] -lt 10)) {
        Write-Error "Python 3.10+ required; found $version"
    }
    Write-Host "Python $version"
}

function Ensure-Venv {
    if (-not (Test-Path ".venv\Scripts\python.exe")) {
        Write-Step "Creating virtual environment"
        python -m venv .venv
    }
    & .\.venv\Scripts\python.exe -m pip install -q -r requirements.txt
}

function Ensure-Ollama {
    if (Test-OllamaApi) {
        Write-Host "Ollama API: http://127.0.0.1:11434"
        return
    }
    if (Test-Command ollama) {
        Write-Host "Starting ollama serve..."
        Start-Process -FilePath (Get-Command ollama).Source -ArgumentList "serve" -WindowStyle Hidden
        $deadline = (Get-Date).AddSeconds(45)
        while ((Get-Date) -lt $deadline) {
            if (Test-OllamaApi) { return }
            Start-Sleep -Seconds 2
        }
    }
    if ($Interactive) {
        Write-Host "Install Ollama: winget install -e --id Ollama.Ollama or https://ollama.com/download" -ForegroundColor Yellow
        $continue = Read-Host "Continue without Ollama? (y/N)"
        if ($continue -notmatch '^[yY]') { exit 1 }
        return
    }
    Write-Error "Ollama not reachable. Install/start Ollama then re-run .\start.ps1"
}

function Select-ModelInteractive {
    $modelsPath = Join-Path $RepoRoot "scripts\recommended-models.json"
    $choices = @()
    if (Test-Path $modelsPath) {
        $choices = Get-Content $modelsPath -Raw | ConvertFrom-Json
    }
    Write-Step "Choose an Ollama model"
    if (Test-Command ollama) { try { ollama list } catch { } }
    $i = 1
    foreach ($m in $choices) {
        Write-Host "  [$i] $($m.id) — $($m.label)"
        $i++
    }
    Write-Host "  [C] Custom tag  [S] Skip download"
    $pick = Read-Host "Selection (default 1 = qwen2.5-coder:7b)"
    if ([string]::IsNullOrWhiteSpace($pick)) { return "qwen2.5-coder:7b" }
    if ($pick -match '^[sS]') {
        $d = Read-Host "Model id [$Model]"
        if ([string]::IsNullOrWhiteSpace($d)) { return $Model }
        return $d.Trim()
    }
    if ($pick -match '^[cC]') {
        return (Read-Host "Ollama model tag").Trim()
    }
    if ($pick -match '^\d+$') {
        $idx = [int]$pick - 1
        if ($idx -ge 0 -and $idx -lt $choices.Count) { return $choices[$idx].id }
    }
    Write-Error "Invalid selection"
}

function Ensure-Model {
    param([string]$ModelId)
    if ($SkipModelPull) { return }
    if (-not (Test-Command ollama) -or -not (Test-OllamaApi)) {
        Write-Host "Cannot verify/pull model (Ollama unavailable)"
        return
    }
    if (Test-ModelPresent -ModelId $ModelId) {
        Write-Host "Model already present: $ModelId"
        return
    }
    Write-Step "Downloading model $ModelId (ollama pull)"
    & ollama pull $ModelId
    if ($LASTEXITCODE -ne 0) { Write-Error "ollama pull failed for $ModelId" }
}

function Write-EnvFile {
    param([string]$ModelId, [int]$AdapterPort)
    $envPath = Join-Path $RepoRoot ".env"
    $example = Join-Path $RepoRoot ".env.example"
    if (-not (Test-Path $envPath) -and (Test-Path $example)) {
        Copy-Item $example $envPath
    }
    $lines = @()
    if (Test-Path $envPath) { $lines = @(Get-Content $envPath) }
    $map = @{
        "DEFAULT_MODEL"     = $ModelId
        "ADAPTER_PORT"      = "$AdapterPort"
        "OLLAMA_KEEP_ALIVE" = "-1"
    }
    foreach ($key in $map.Keys) {
        $found = $false
        for ($j = 0; $j -lt $lines.Count; $j++) {
            if ($lines[$j] -match "^\s*$key\s*=") {
                $lines[$j] = "$key=$($map[$key])"
                $found = $true
                break
            }
        }
        if (-not $found) { $lines += "$key=$($map[$key])" }
    }
    Set-Content -Path $envPath -Value $lines -Encoding utf8
}

function Ensure-OpenCodeCli {
    $oc = Get-Command opencode -ErrorAction SilentlyContinue
    if ($oc) {
        try { Write-Host "OpenCode $(opencode --version 2>&1)" } catch { }
        return $true
    }
    Write-Step "Installing OpenCode CLI (@opencode/cli via npm)"
    if (-not (Test-Command npm)) {
        if ($Interactive) {
            Write-Host "npm not found. Install Node.js or OpenCode manually." -ForegroundColor Yellow
            return $false
        }
        Write-Error "OpenCode not found and npm missing. Install Node.js then re-run .\start.ps1"
    }
    npm install -g @opencode/cli
    return $null -ne (Get-Command opencode -ErrorAction SilentlyContinue)
}

function Merge-OpenCodeConfig {
    param([string]$ModelId, [int]$AdapterPort, [string]$RtlLang)
    $merge = Join-Path $RepoRoot "scripts\merge_opencode_config.py"
    $args = @("--model", $ModelId, "--port", "$AdapterPort")
    if ($RtlLang) { $args += @("--rtl", $RtlLang) }
    & .\.venv\Scripts\python.exe $merge @args
}

function Install-RtlPlugin {
    if (-not (Get-Command opencode -ErrorAction SilentlyContinue)) { return }
    Write-Host "Installing OpenCode RTL plugin (opencode-rtl) for Persian/Arabic display..."
    try {
        & opencode plugin add opencode-rtl 2>&1 | Out-Host
    } catch {
        Write-Host "Could not install opencode-rtl automatically. Run: opencode plugin add opencode-rtl" -ForegroundColor Yellow
    }
}

function Resolve-OpenCodeDirectory {
    param([string]$ExplicitPath)
    $candidates = @()
    if ($ExplicitPath) { $candidates += $ExplicitPath }
    if ($env:OPENCODE_WORKDIR) { $candidates += $env:OPENCODE_WORKDIR }
    foreach ($c in $candidates) {
        if ([string]::IsNullOrWhiteSpace($c)) { continue }
        $resolved = $c.Trim()
        if (Test-Path -LiteralPath $resolved) {
            return (Resolve-Path -LiteralPath $resolved).Path
        }
        Write-Host "Project path not found: $resolved" -ForegroundColor Yellow
    }
    if ($Interactive) {
        $ask = Read-Host "مسیر پوشهٔ پروژه‌ای که می‌خواهید روی آن کار کنید (نه پوشه adapter)"
        if (-not [string]::IsNullOrWhiteSpace($ask) -and (Test-Path -LiteralPath $ask)) {
            return (Resolve-Path -LiteralPath $ask).Path
        }
    }
    return $null
}

# --- run ---
Write-Host "Local Tool Adapter | model=$Model | adapter port=$Port" -ForegroundColor Green

Ensure-Python
Ensure-Venv
Ensure-Ollama

if ($Interactive) {
    $Model = Select-ModelInteractive
    $pIn = Read-Host "Adapter port [$Port]"
    if (-not [string]::IsNullOrWhiteSpace($pIn)) { $Port = [int]$pIn }
    $pull = Read-Host "Pull model '$Model' if missing? (Y/n)"
    if ($pull -match '^[nN]') { $SkipModelPull = $true }
}

Ensure-Model -ModelId $Model
Write-EnvFile -ModelId $Model -AdapterPort $Port
$hasOc = Ensure-OpenCodeCli
$rtlLang = $null
if ($EnableRtl) { $rtlLang = "fa" }
Merge-OpenCodeConfig -ModelId $Model -AdapterPort $Port -RtlLang $rtlLang
if ($EnableRtl -and $hasOc) { Install-RtlPlugin }

Write-Step "Starting adapter stack"
& (Join-Path $RepoRoot "scripts\start-stack.ps1")

Write-Host @"

Ready:
  Adapter  http://127.0.0.1:${Port}/health
  Model    $Model
  OpenCode model key: ollama-adapter/$Model

"@ -ForegroundColor Green

if ($LaunchOpenCode) {
    if (-not $hasOc) { $hasOc = Ensure-OpenCodeCli }
    if ($hasOc) {
        $workDir = Resolve-OpenCodeDirectory -ExplicitPath $ProjectPath
        Write-Step "Launching OpenCode"
        if ($workDir) {
            Write-Host "Workspace: $workDir"
            & opencode $workDir
        } else {
            Write-Host @"
OpenCode needs your real project folder, not the adapter repo.
  .\start.ps1 -Project C:\path\to\your\app
  or: `$env:OPENCODE_WORKDIR = 'C:\path\to\your\app'
"@ -ForegroundColor Yellow
            & opencode
        }
    } else {
        Write-Host "OpenCode not available. Start adapter is running; install CLI and run: opencode <project-dir>" -ForegroundColor Yellow
    }
}