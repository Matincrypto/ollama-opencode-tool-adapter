# Persist default OpenCode workspace (real project, not adapter repo).
$ErrorActionPreference = "Stop"

function Get-AdapterWorkspaceConfigFile {
    $dir = Join-Path $env:USERPROFILE ".config\opencode"
    if (-not (Test-Path $dir)) {
        New-Item -ItemType Directory -Force -Path $dir | Out-Null
    }
    return Join-Path $dir "adapter-workspace.txt"
}

function Get-SavedAdapterWorkspace {
    $file = Get-AdapterWorkspaceConfigFile
    if (-not (Test-Path $file)) { return $null }
    $path = (Get-Content $file -Raw).Trim()
    if ([string]::IsNullOrWhiteSpace($path)) { return $null }
    if (-not (Test-Path -LiteralPath $path)) {
        Write-Host "Saved workspace missing on disk: $path" -ForegroundColor Yellow
        return $null
    }
    return (Resolve-Path -LiteralPath $path).Path
}

function Set-SavedAdapterWorkspace {
    param([string]$Path)
    $resolved = (Resolve-Path -LiteralPath $Path).Path
    $adapterRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
    if ($resolved -eq $adapterRoot) {
        Write-Error "Workspace cannot be the adapter repo itself. Choose your application project folder."
    }
    Set-Content -Path (Get-AdapterWorkspaceConfigFile) -Value $resolved -Encoding utf8
    return $resolved
}

function Resolve-AdapterWorkspace {
    param(
        [string]$ExplicitPath,
        [switch]$PromptIfMissing
    )
    if (-not [string]::IsNullOrWhiteSpace($ExplicitPath)) {
        if (-not (Test-Path -LiteralPath $ExplicitPath)) {
            Write-Error "Project path not found: $ExplicitPath"
        }
        return Set-SavedAdapterWorkspace -Path $ExplicitPath
    }
    if ($env:OPENCODE_WORKDIR -and (Test-Path -LiteralPath $env:OPENCODE_WORKDIR)) {
        return Set-SavedAdapterWorkspace -Path $env:OPENCODE_WORKDIR
    }
    $saved = Get-SavedAdapterWorkspace
    if ($saved) { return $saved }
    if ($PromptIfMissing) {
        Write-Host ""
        Write-Host "OpenCode must start in YOUR project folder (not local-tool-adapter)." -ForegroundColor Cyan
        $ask = Read-Host "مسیر پوشه پروژه"
        if (-not [string]::IsNullOrWhiteSpace($ask)) {
            return Resolve-AdapterWorkspace -ExplicitPath $ask
        }
    }
    return $null
}

function Start-OpenCodeInWorkspace {
    param([string]$WorkDir)
    if (-not (Test-Path -LiteralPath $WorkDir)) {
        Write-Error "Workspace not found: $WorkDir"
    }
    $resolved = (Resolve-Path -LiteralPath $WorkDir).Path
    Write-Host "OpenCode workspace (cwd): $resolved" -ForegroundColor Green
    Push-Location $resolved
    try {
        # opencode uses process cwd when no directory arg; avoids Windows npm arg forwarding issues.
        & opencode
    } finally {
        Pop-Location
    }
}