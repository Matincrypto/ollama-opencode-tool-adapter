# One command: adapter + OpenCode in YOUR project folder (not this repo).
# Usage:  .\start.ps1 -Project C:\path\to\your\app
param(
    [string]$Project = "",
    [switch]$NoRtl
)
$ErrorActionPreference = "Stop"
$params = @{
    Model          = "qwen2.5-coder:7b"
    LaunchOpenCode = $true
    EnableRtl      = (-not $NoRtl)
}
if ($Project) { $params.ProjectPath = $Project }
& "$PSScriptRoot\scripts\bootstrap.ps1" @params