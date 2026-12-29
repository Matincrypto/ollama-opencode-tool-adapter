# One command: adapter + OpenCode in YOUR project folder (not this repo).
# Usage:  .\start.ps1 -Project C:\path\to\your\app
param(
    [Parameter(Mandatory = $false)]
    [string]$Project = "",
    [switch]$NoRtl,
    [switch]$SetWorkspaceOnly
)
if ($SetWorkspaceOnly) {
    . "$PSScriptRoot\scripts\workspace.ps1"
    if (-not $Project) {
        $Project = Read-Host "مسیر پوشه پروژه"
    }
    $p = Set-SavedAdapterWorkspace -Path $Project
    Write-Host "Saved workspace: $p"
    exit 0
}
$ErrorActionPreference = "Stop"
$params = @{
    Model          = "qwen2.5-coder:7b"
    LaunchOpenCode = $true
    EnableRtl      = (-not $NoRtl)
}
if ($Project) { $params.ProjectPath = $Project }
& "$PSScriptRoot\scripts\bootstrap.ps1" @params