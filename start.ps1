# One command after git clone: setup + default model + adapter + OpenCode TUI.
# Usage:  git clone <repo> && cd local-tool-adapter && .\start.ps1
$ErrorActionPreference = "Stop"
& "$PSScriptRoot\scripts\bootstrap.ps1" -Model "qwen2.5-coder:7b" -LaunchOpenCode