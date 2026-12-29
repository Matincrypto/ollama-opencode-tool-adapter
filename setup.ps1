# Interactive setup (pick model, prompts). For one-shot use: .\start.ps1
$ErrorActionPreference = "Stop"
& "$PSScriptRoot\scripts\bootstrap.ps1" -Model "qwen2.5-coder:7b" -Interactive