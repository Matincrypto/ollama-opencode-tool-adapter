# Security policy

## Scope

This project is a **local HTTP proxy** between an OpenAI-compatible client (e.g. OpenCode) and Ollama. It rewrites assistant messages when they contain validated tool-call JSON.

## Threat model

- **Intended deployment:** loopback (`127.0.0.1`), single developer machine.
- **Trust boundary:** the client (OpenCode) supplies `tools`; the model is untrusted.
- **Non-goals:** authenticating users, sandboxing tool execution, filtering prompt content.

## Guarantees

1. Tools are **not executed** in the adapter.
2. Tool names must appear in the **current request** `tools` list.
3. Arguments must pass the **JSON Schema** for that tool.
4. Failed validation leaves the **original assistant text**; no synthetic `tool_calls`.

## Recommendations

- Do not expose `ADAPTER_PORT` to untrusted networks without a reverse proxy and auth.
- Treat `DEBUG=true` as potentially sensitive (may log upstream error bodies).
- Keep Ollama and this adapter on the same trusted host.

## Reporting

If you find a validation bypass or a case where unapproved tools could be emitted as `tool_calls`, please open a GitHub issue with a minimal reproduction request/response pair.