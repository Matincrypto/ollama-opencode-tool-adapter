# Contributing

Thanks for helping improve the adapter.

## Setup

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
pytest -q
```

On Linux/macOS use `requirements-dev.txt` and `python3 -m venv .venv`.

## Guidelines

- Keep changes **minimal** and focused on detection, validation, or OpenAI compatibility.
- Do **not** weaken schema validation or hardcode client-specific tool names.
- Add tests for new detection or normalization behavior.
- Update README or `docs/ARCHITECTURE.md` when behavior changes.

## Pull requests

1. Fork and branch from `main`.
2. Ensure CI passes (`pytest -q`).
3. Describe the user-visible behavior change and security impact (if any).