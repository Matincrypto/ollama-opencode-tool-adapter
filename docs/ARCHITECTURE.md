# Architecture

## Components

| Module | Responsibility |
|--------|----------------|
| `app/routes/chat.py` | `POST /v1/chat/completions` — read `tools` from body, call Ollama, normalize, JSON or SSE |
| `app/routes/models.py` | `GET /v1/models` — proxy to Ollama |
| `app/services/ollama_client.py` | HTTP client, errors → `502` / typed JSON error |
| `app/services/tool_detector.py` | Parse assistant `content` for tool-call-shaped JSON |
| `app/validators/tool_validator.py` | Build registry from request `tools`; Draft 2020-12 validation |
| `app/services/response_normalizer.py` | Decide passthrough vs `tool_calls`; set `finish_reason` |
| `app/services/stream_encoder.py` | Completion → OpenAI SSE chunks + `[DONE]` |
| `app/logging_config.py` | Structured fields on stdout log lines |

## Request flow (non-streaming)

1. Client sends OpenAI chat completion payload including optional `tools`.
2. Adapter forces `stream: false` to Ollama (full message for detection).
3. `normalize_chat_completion_response` walks each choice `message`.
4. If `message.tool_calls` already set → passthrough.
5. Else if `content` is string → `detect_tool_calls_in_content` → `validate_tool_call` per call.
6. On full success → `content: null`, generate `tool_calls` IDs, `finish_reason: tool_calls`.
7. Log `action`, `validated_calls`, `rejected`, `available_tools`.

## Design choices

**Why validate against request tools?**  
OpenCode defines the agent tool surface per session/project. Accepting arbitrary JSON would let model hallucinations trigger unintended tool names.

**Why reject partial multi-call arrays?**  
Avoid silently dropping failed calls while executing others — keeps agent state aligned with what the model actually intended.

**Why pseudo-streaming?**  
Tool detection needs the full assistant string (or full upstream message). Chunking happens after normalization so OpenCode still receives standard SSE `tool_calls` deltas.

## Extension points

- New detection shapes: extend `tool_detector.py` only; keep validator strict.
- New clients: any OpenAI-compatible `baseURL`; no OpenCode-specific code in the hot path.
- Custom ports/models: `.env` + `merge_opencode_config.py` (setup scripts automate on Windows).