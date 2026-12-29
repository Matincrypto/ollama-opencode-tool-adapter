# Publishing checklist (GitHub)

Use this before the first public push.

## Repository settings

1. Create repo on GitHub (suggested name: `ollama-opencode-tool-adapter` or `ollama-opencode-tool-adapter`).
2. Replace `Matincrypto` in `README.md` badge and clone URLs.
3. Add **Topics**: `ollama`, `opencode`, `tool-calling`, `openai-compatible`, `fastapi`, `local-llm`, `agent`.
4. Set **About** description (copy from README first paragraph).
5. Enable **Actions** (CI workflow in `.github/workflows/ci.yml`).

## Files that must ship

- `app/` — core service
- `requirements.txt`, `requirements-dev.txt`, `.env.example`
- `LICENSE`, `README.md`, `SECURITY.md`, `CONTRIBUTING.md`
- `docs/ARCHITECTURE.md`
- Windows: `start.ps1`, `setup.ps1`, `run.ps1`, `scripts/*`
- Unix: `start.sh` (chmod +x after clone on macOS/Linux)

## Do not commit

- `.venv/`, `.pytest_cache/`, `.env`, `adapter.log`, `.adapter.pid`

Verify: `git status` — only intentional files.

## Suggested first commands

```powershell
cd path/to/ollama-opencode-tool-adapter
git init
git add LICENSE README.md SECURITY.md CONTRIBUTING.md requirements.txt requirements-dev.txt .env.example .gitignore
git add app tests docs scripts .github start.ps1 setup.ps1 run.ps1 start.sh
git commit -m "Initial release: Ollama OpenCode tool-call adapter"
git remote add origin https://github.com/Matincrypto/ollama-opencode-tool-adapter.git
git branch -M main
git push -u origin main
```

## Star-quality tips

- Add a **screenshot** or short **asciinema** of OpenCode running a tool after adapter normalize (issue #1 / README later).
- Pin **default model** `qwen2.5-coder:7b` in README but stress **any** Ollama tag works.
- Link from README to OpenCode docs and Ollama tool support.

## What reviewers care about

- **Security:** validation, no tool execution in adapter (`SECURITY.md`).
- **Tests:** 47+ unit tests, no live Ollama in CI.
- **Clarity:** before/after JSON in README.