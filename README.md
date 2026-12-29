# ollama-opencode-tool-adapter

**Ollama + OpenCode tool calling** — OpenAI-compatible proxy that turns local LLM tool JSON into real `tool_calls` for [OpenCode](https://opencode.ai) agents.

Keywords: *Ollama tools*, *OpenCode local model*, *OpenAI tool_calls*, *JSON Schema validation*, *FastAPI*, *local coding agent*.

Many Ollama models (especially smaller coders) answer with tool intent as **plain JSON inside `message.content`**, not as structured `message.tool_calls`. OpenCode and other OpenAI-compatible clients expect the standard shape. This adapter sits in the middle: it **detects**, **validates**, and **rewrites** — nothing more.

```
OpenCode / any OpenAI client  →  Adapter :11435  →  Ollama :11434
                                      │
                          validate against request `tools`
                          (never executes tools)
```

[![CI](https://github.com/Matincrypto/ollama-opencode-tool-adapter/actions/workflows/ci.yml/badge.svg)](https://github.com/Matincrypto/ollama-opencode-tool-adapter/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)

---

## Why this exists

| Without adapter | With adapter |
|-----------------|--------------|
| Model prints `{"name":"grep","arguments":{...}}` as chat text | Same JSON becomes `tool_calls` + `finish_reason: "tool_calls"` |
| OpenCode does not execute the tool | OpenCode runs the tool and continues the agent loop |
| Inconsistent: sometimes works when the model formats native `tool_calls` | Same normalization path every time |

The adapter is **project-agnostic**: tool names and JSON Schemas come **only** from each request’s `tools` array (whatever OpenCode sends for that repo). No hardcoded `grep` / `read` lists. No cloud APIs.

---

## Features

- **OpenAI-compatible API** — `POST /v1/chat/completions`, `GET /v1/models`, `GET /health`
- **Strict validation** — JSON Schema (Draft 2020-12) per request; unknown tools and bad arguments stay as plain text (never faked as success)
- **Robust detection** — fenced JSON, NDJSON, embedded JSON in prose, OpenAI `{"function":{...}}` wrapper, trailing text after valid tool JSON
- **Streaming** — `stream: true` returns SSE with `tool_calls` deltas (buffered normalize-then-chunk)
- **Structured logging** — each completion logs `request_id`, `action`, `validated_calls`, `rejected` + reasons, `available_tools`
- **One-command Windows setup** — `.\start.ps1` after clone (venv, model pull, OpenCode config, adapter + TUI)

---

## How it works

```mermaid
sequenceDiagram
    participant OC as OpenCode
    participant AD as Adapter
    participant OL as Ollama

    OC->>AD: chat/completions + tools[]
    AD->>OL: forward (stream=false upstream)
    OL-->>AD: assistant content (JSON or text)
    alt valid tool JSON + schema OK
        AD-->>OC: message.tool_calls, finish_reason tool_calls
    else invalid / no tools / not tool shape
        AD-->>OC: original message unchanged
    end
    Note over OC: OpenCode executes tools locally
```

**Normalization** runs only when all of the following hold:

1. Parsed JSON (optional ` ```json ` fence) with tool-call shape (`name`/`tool` + `arguments`, or array thereof)
2. Every name exists in the request `tools` list
3. Arguments pass that tool’s schema
4. For arrays: **all** items pass (no partial conversion)

Upstream responses that already contain `tool_calls` are passed through unchanged.

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for module layout and decision log.

---

## Quick start (Windows)

**Prerequisites:** [Python 3.10+](https://www.python.org/downloads/), [Ollama](https://ollama.com), [OpenCode 2.x](https://opencode.ai/docs/) (optional: installed by setup via `npm i -g @opencode/cli`).

```powershell
git clone https://github.com/Matincrypto/ollama-opencode-tool-adapter.git
cd local-tool-adapter
.\start.ps1
```

Default model: `qwen2.5-coder:7b` (skipped if already in `ollama list`). Then OpenCode opens with provider `ollama-adapter` → `http://127.0.0.1:11435/v1`.

| Command | Purpose |
|---------|---------|
| `.\start.ps1` | Full bootstrap + launch `opencode` |
| `.\setup.ps1` | Interactive (other model, prompts) |
| `.\scripts\start-stack.ps1` | Ollama + adapter in background |
| `.\scripts\stop-stack.ps1` | Stop background adapter |
| `.\run.ps1` | Foreground adapter (development) |

Health: `http://127.0.0.1:11435/health` — API docs: `http://127.0.0.1:11435/docs`

---

## Quick start (Linux / macOS)

Core service only (manual OpenCode config):

```bash
git clone https://github.com/Matincrypto/ollama-opencode-tool-adapter.git
cd local-tool-adapter
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # edit DEFAULT_MODEL if needed
ollama pull qwen2.5-coder:7b
uvicorn app.main:app --host 127.0.0.1 --port 11435
```

Merge OpenCode config:

```bash
python scripts/merge_opencode_config.py --model qwen2.5-coder:7b --port 11435
```

Point OpenCode’s OpenAI-compatible provider at `http://127.0.0.1:11435/v1` (see [OpenCode providers](https://opencode.ai/docs/providers/)). Default model key: `ollama-adapter/<your-ollama-tag>`.

Optional helper: `./start.sh` (same idea as Windows `start.ps1` where supported).

---

## Configuration

| Variable | Default | Description |
|----------|---------|-------------|
| `OLLAMA_BASE_URL` | `http://127.0.0.1:11434` | Ollama base URL |
| `DEFAULT_MODEL` | `qwen2.5-coder:7b` | Fallback when request omits `model` |
| `ADAPTER_HOST` | `127.0.0.1` | Bind address |
| `ADAPTER_PORT` | `11435` | Listen port |
| `DEBUG` | `false` | Verbose logging |
| `REQUEST_TIMEOUT` | `180` | Upstream HTTP timeout (seconds) |

Copy `.env.example` to `.env` or let `start.ps1` create it.

---

## Example: before / after

**Ollama returns (inside `choices[0].message.content`):**

```json
{"name":"search","arguments":{"query":"auth middleware"}}
```

**Adapter returns (when `search` is in request `tools` and args validate):**

```json
{
  "choices": [{
    "message": {
      "role": "assistant",
      "content": null,
      "tool_calls": [{
        "id": "call_…",
        "type": "function",
        "function": {
          "name": "search",
          "arguments": "{\"query\":\"auth middleware\"}"
        }
      }]
    },
    "finish_reason": "tool_calls"
  }]
}
```

If `search` is **not** in `tools` or schema fails, the original string content is returned and logs show `passthrough_validation_failed` with `rejected` reasons.

---

## Security model

- **Does not execute tools** — execution stays in OpenCode / your client.
- **Does not widen the tool surface** — only names present in the incoming `tools` array are accepted.
- **Does not bypass validation** — invalid JSON is never promoted to `tool_calls`.
- **Local only** — designed for `127.0.0.1` Ollama; no telemetry or external model APIs.

Details: [SECURITY.md](SECURITY.md)

---

## Development

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
pytest -q
```

Integration (live Ollama + adapter):

```powershell
.\run.ps1
.\tests\integration_test.ps1
```

---

## Limitations

- Streaming is **normalize-then-chunk**, not token-by-token from Ollama.
- Cannot fix wrong tool names or weak models that ignore schemas.
- Multi-tool arrays: one failure rejects the whole batch.
- Ollama-native `tool_calls` are not re-validated (passthrough).

---

## Contributing

Issues and PRs welcome. Run `pytest -q` before submitting. See [CONTRIBUTING.md](CONTRIBUTING.md).

---

## License

[MIT](LICENSE)