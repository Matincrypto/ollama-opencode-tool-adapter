# Run once after: gh auth login (https://github.com/login/device)
$ErrorActionPreference = "Stop"
$gh = "$env:ProgramFiles\GitHub CLI\gh.exe"
$repo = "ollama-opencode-tool-adapter"
$owner = "Matincrypto"
Set-Location (Split-Path $PSScriptRoot -Parent)

& $gh auth status
if ($LASTEXITCODE -ne 0) {
    Write-Host "Run: gh auth login" -ForegroundColor Yellow
    exit 1
}

& $gh repo create "$owner/$repo" --public --source . --remote origin `
    --description "Ollama tool calls for OpenCode: OpenAI-compatible adapter with JSON Schema validation (FastAPI, local agents)" `
    --push 2>&1
if ($LASTEXITCODE -ne 0) {
    # Repo may already exist
    git remote remove origin 2>$null
    git remote add origin "https://github.com/$owner/$repo.git"
    git push -u origin main
}

& $gh repo edit "$owner/$repo" `
    --add-topic ollama --add-topic opencode --add-topic tool-calling `
    --add-topic openai-compatible --add-topic fastapi --add-topic local-llm `
    --add-topic coding-agent --add-topic llm-tools

Write-Host "`nhttps://github.com/$owner/$repo" -ForegroundColor Green