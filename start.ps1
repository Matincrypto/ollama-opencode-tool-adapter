# One command: adapter + OpenCode in YOUR project folder (not this repo).
# Usage:  .\start.ps1 -Project "C:\path with spaces\your\app"
param(
    [Parameter(Mandatory = $false)]
    [string]$Project = "",
    [switch]$NoRtl,
    [switch]$SetWorkspaceOnly,
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$ProjectRest
)
# Paths with spaces must be quoted; this joins extra tokens: Desktop\QC code\qc
if ($ProjectRest -and $ProjectRest.Count -gt 0) {
    $tail = ($ProjectRest -join " ").Trim()
    if ($Project) { $Project = "$Project $tail" } else { $Project = $tail }
}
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