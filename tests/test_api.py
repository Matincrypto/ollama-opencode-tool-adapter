import json
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.main import app

client = TestClient(app)


def _parse_sse_body(text: str) -> list:
    parsed = []
    for block in text.replace("\r\n", "\n").split("\n\n"):
        block = block.strip()
        if not block:
            continue
        assert block.startswith("data: ")
        payload = block[len("data: ") :]
        if payload == "[DONE]":
            parsed.append("[DONE]")
        else:
            parsed.append(json.loads(payload))
    return parsed

TOOLS_PAYLOAD = [
    {
        "type": "function",
        "function": {
            "name": "get_weather",
            "parameters": {
                "type": "object",
                "properties": {"city": {"type": "string"}},
                "required": ["city"],
            },
        },
    }
]

MULTI_TOOLS_PAYLOAD = TOOLS_PAYLOAD + [
    {
        "type": "function",
        "function": {
            "name": "glob",
            "parameters": {
                "type": "object",
                "properties": {"pattern": {"type": "string"}},
                "required": ["pattern"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read",
            "parameters": {
                "type": "object",
                "properties": {"path": {"type": "string"}},
                "required": ["path"],
            },
        },
    },
]


def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


@patch("app.routes.models.OllamaClient.list_models", new_callable=AsyncMock)
def test_models_proxy(mock_list):
    mock_list.return_value = {
        "object": "list",
        "data": [{"id": "qwen2.5-coder:7b", "object": "model"}],
    }
    r = client.get("/v1/models")
    assert r.status_code == 200
    assert r.json()["data"][0]["id"] == "qwen2.5-coder:7b"


@patch("app.routes.chat.OllamaClient.chat_completions", new_callable=AsyncMock)
def test_keep_alive_forwarded_to_ollama(mock_chat, monkeypatch):
    monkeypatch.setenv("OLLAMA_KEEP_ALIVE", "-1")
    get_settings.cache_clear()
    mock_chat.return_value = {
        "id": "chatcmpl-k",
        "choices": [{"index": 0, "message": {"role": "assistant", "content": "ok"}, "finish_reason": "stop"}],
    }
    client.post(
        "/v1/chat/completions",
        json={"model": "qwen2.5-coder:7b", "messages": [{"role": "user", "content": "hi"}]},
    )
    payload = mock_chat.await_args.args[0]
    assert payload["keep_alive"] == -1
    get_settings.cache_clear()


@patch("app.routes.chat.OllamaClient.chat_completions", new_callable=AsyncMock)
def test_chat_normalizes_tool_call(mock_chat):
    mock_chat.return_value = {
        "id": "chatcmpl-1",
        "object": "chat.completion",
        "choices": [
            {
                "index": 0,
                "message": {
                    "role": "assistant",
                    "content": '{"name":"get_weather","arguments":{"city":"Tehran"}}',
                },
                "finish_reason": "stop",
            }
        ],
    }
    r = client.post(
        "/v1/chat/completions",
        json={
            "model": "qwen2.5-coder:7b",
            "messages": [{"role": "user", "content": "weather in Tehran"}],
            "tools": TOOLS_PAYLOAD,
            "stream": False,
        },
    )
    assert r.status_code == 200
    data = r.json()
    msg = data["choices"][0]["message"]
    assert msg.get("tool_calls")
    assert msg["content"] is None


@patch("app.routes.chat.OllamaClient.chat_completions", new_callable=AsyncMock)
def test_chat_consecutive_ndjson_two_tools(mock_chat):
    content = (
        '{"name": "glob", "arguments": {"pattern": "**/*.php"}}\n'
        '{"name": "read", "arguments": {"path": "composer.json"}}'
    )
    mock_chat.return_value = {
        "id": "chatcmpl-multi",
        "object": "chat.completion",
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": content},
                "finish_reason": "stop",
            }
        ],
    }
    r = client.post(
        "/v1/chat/completions",
        json={
            "model": "qwen2.5-coder:7b",
            "messages": [{"role": "user", "content": "find and read"}],
            "tools": MULTI_TOOLS_PAYLOAD,
            "stream": False,
        },
    )
    assert r.status_code == 200
    tool_calls = r.json()["choices"][0]["message"]["tool_calls"]
    assert len(tool_calls) == 2
    assert tool_calls[0]["function"]["name"] == "glob"
    assert tool_calls[1]["function"]["name"] == "read"


@patch("app.routes.chat.OllamaClient.chat_completions", new_callable=AsyncMock)
def test_chat_invalid_tool_name_not_normalized(mock_chat):
    mock_chat.return_value = {
        "id": "chatcmpl-bad",
        "object": "chat.completion",
        "choices": [
            {
                "index": 0,
                "message": {
                    "role": "assistant",
                    "content": '{"name":"not_registered","arguments":{"x":1}}',
                },
                "finish_reason": "stop",
            }
        ],
    }
    r = client.post(
        "/v1/chat/completions",
        json={
            "model": "qwen2.5-coder:7b",
            "messages": [{"role": "user", "content": "x"}],
            "tools": TOOLS_PAYLOAD,
        },
    )
    msg = r.json()["choices"][0]["message"]
    assert not msg.get("tool_calls")
    assert "not_registered" in msg["content"]


@patch("app.routes.chat.OllamaClient.chat_completions", new_callable=AsyncMock)
def test_tool_result_round_trip_forwarded(mock_chat):
    mock_chat.return_value = {
        "id": "chatcmpl-2",
        "object": "chat.completion",
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": "It is 25C in Tehran."},
                "finish_reason": "stop",
            }
        ],
    }
    r = client.post(
        "/v1/chat/completions",
        json={
            "model": "qwen2.5-coder:7b",
            "messages": [
                {"role": "user", "content": "weather"},
                {
                    "role": "assistant",
                    "tool_calls": [
                        {
                            "id": "call_abc",
                            "type": "function",
                            "function": {
                                "name": "get_weather",
                                "arguments": '{"city":"Tehran"}',
                            },
                        }
                    ],
                },
                {
                    "role": "tool",
                    "tool_call_id": "call_abc",
                    "content": '{"temp_c":25}',
                },
            ],
            "tools": TOOLS_PAYLOAD,
        },
    )
    assert r.status_code == 200
    mock_chat.assert_awaited_once()
    call = mock_chat.await_args
    payload = call.args[1] if len(call.args) > 1 else call.args[0]
    assert any(m.get("role") == "tool" for m in payload["messages"])


@patch("app.routes.models.OllamaClient.list_models", new_callable=AsyncMock)
def test_ollama_unavailable(mock_list):
    from app.services.ollama_client import OllamaClientError

    mock_list.side_effect = OllamaClientError("Unable to connect to Ollama")
    r = client.get("/v1/models")
    assert r.status_code == 502


@patch("app.routes.chat.OllamaClient.chat_completions", new_callable=AsyncMock)
def test_streaming_normal_text(mock_chat):
    mock_chat.return_value = {
        "id": "chatcmpl-s1",
        "object": "chat.completion",
        "created": 1,
        "model": "qwen2.5-coder:7b",
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": "Hi there"},
                "finish_reason": "stop",
            }
        ],
    }
    with client.stream(
        "POST",
        "/v1/chat/completions",
        json={
            "model": "qwen2.5-coder:7b",
            "messages": [{"role": "user", "content": "hi"}],
            "stream": True,
        },
    ) as r:
        assert r.status_code == 200
        assert "text/event-stream" in r.headers.get("content-type", "")
        body = "".join(r.iter_text())
    payload = mock_chat.await_args.args[1] if len(mock_chat.await_args.args) > 1 else mock_chat.await_args.args[0]
    assert payload["stream"] is False
    events = _parse_sse_body(body)
    assert events[-1] == "[DONE]"
    deltas = [
        e["choices"][0]["delta"]
        for e in events
        if e != "[DONE]" and e.get("choices")
    ]
    text = "".join(d.get("content", "") for d in deltas)
    assert text == "Hi there"
    finish = [
        e["choices"][0]["finish_reason"]
        for e in events
        if e != "[DONE]" and e.get("choices") and e["choices"][0].get("finish_reason")
    ]
    assert finish[-1] == "stop"


@patch("app.routes.chat.OllamaClient.chat_completions", new_callable=AsyncMock)
def test_streaming_tool_calls(mock_chat):
    mock_chat.return_value = {
        "id": "chatcmpl-s2",
        "object": "chat.completion",
        "model": "qwen2.5-coder:7b",
        "choices": [
            {
                "index": 0,
                "message": {
                    "role": "assistant",
                    "content": '{"name":"get_weather","arguments":{"city":"Tehran"}}',
                },
                "finish_reason": "stop",
            }
        ],
    }
    r = client.post(
        "/v1/chat/completions",
        json={
            "model": "qwen2.5-coder:7b",
            "messages": [{"role": "user", "content": "weather"}],
            "tools": TOOLS_PAYLOAD,
            "stream": True,
        },
    )
    assert r.status_code == 200
    events = _parse_sse_body(r.text)
    assert events[-1] == "[DONE]"
    tool_parts = []
    for e in events:
        if e == "[DONE]" or not e.get("choices"):
            continue
        for tc in e["choices"][0].get("delta", {}).get("tool_calls", []) or []:
            tool_parts.append(tc)
    names = [p["function"]["name"] for p in tool_parts if p.get("function", {}).get("name")]
    assert "get_weather" in names
    args = "".join(
        p.get("function", {}).get("arguments", "")
        for p in tool_parts
        if "function" in p
    )
    assert json.loads(args) == {"city": "Tehran"}
    finish = [
        e["choices"][0]["finish_reason"]
        for e in events
        if e != "[DONE]" and e.get("choices") and e["choices"][0].get("finish_reason")
    ]
    assert finish[-1] == "tool_calls"


@patch("app.routes.chat.OllamaClient.chat_completions", new_callable=AsyncMock)
def test_streaming_consecutive_two_tool_calls(mock_chat):
    content = (
        '{"name":"glob","arguments":{"pattern":"**/*"}}\n'
        '{"name":"read","arguments":{"path":"composer.json"}}'
    )
    mock_chat.return_value = {
        "id": "chatcmpl-s2b",
        "object": "chat.completion",
        "model": "qwen2.5-coder:7b",
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": content},
                "finish_reason": "stop",
            }
        ],
    }
    r = client.post(
        "/v1/chat/completions",
        json={
            "model": "qwen2.5-coder:7b",
            "messages": [{"role": "user", "content": "go"}],
            "tools": MULTI_TOOLS_PAYLOAD,
            "stream": True,
        },
    )
    events = _parse_sse_body(r.text)
    indexes = set()
    names = []
    for e in events:
        if e == "[DONE]" or not e.get("choices"):
            continue
        for tc in e["choices"][0].get("delta", {}).get("tool_calls", []) or []:
            if "index" in tc:
                indexes.add(tc["index"])
            fn = tc.get("function", {})
            if fn.get("name"):
                names.append(fn["name"])
    assert indexes == {0, 1}
    assert names == ["glob", "read"]


@patch("app.routes.chat.OllamaClient.chat_completions", new_callable=AsyncMock)
def test_streaming_malformed_tool_json(mock_chat):
    mock_chat.return_value = {
        "id": "chatcmpl-s3",
        "object": "chat.completion",
        "model": "qwen2.5-coder:7b",
        "choices": [
            {
                "index": 0,
                "message": {
                    "role": "assistant",
                    "content": '{"name":"get_weather","arguments":{"city":123}}',
                },
                "finish_reason": "stop",
            }
        ],
    }
    r = client.post(
        "/v1/chat/completions",
        json={
            "model": "qwen2.5-coder:7b",
            "messages": [{"role": "user", "content": "weather"}],
            "tools": TOOLS_PAYLOAD,
            "stream": True,
        },
    )
    events = _parse_sse_body(r.text)
    deltas = [
        e["choices"][0]["delta"]
        for e in events
        if e != "[DONE]" and e.get("choices")
    ]
    text = "".join(d.get("content", "") for d in deltas)
    assert "get_weather" in text
    assert not any(d.get("tool_calls") for d in deltas)


@patch("app.routes.chat.OllamaClient.chat_completions", new_callable=AsyncMock)
def test_streaming_without_tools(mock_chat):
    mock_chat.return_value = {
        "id": "chatcmpl-s4",
        "object": "chat.completion",
        "model": "qwen2.5-coder:7b",
        "choices": [
            {
                "index": 0,
                "message": {
                    "role": "assistant",
                    "content": '{"name":"get_weather","arguments":{"city":"Tehran"}}',
                },
                "finish_reason": "stop",
            }
        ],
    }
    r = client.post(
        "/v1/chat/completions",
        json={
            "model": "qwen2.5-coder:7b",
            "messages": [{"role": "user", "content": "weather"}],
            "stream": True,
        },
    )
    events = _parse_sse_body(r.text)
    deltas = [
        e["choices"][0]["delta"]
        for e in events
        if e != "[DONE]" and e.get("choices")
    ]
    text = "".join(d.get("content", "") for d in deltas)
    assert "get_weather" in text


@patch("app.routes.chat.OllamaClient.chat_completions", new_callable=AsyncMock)
def test_openai_compatible_shape(mock_chat):
    mock_chat.return_value = {
        "id": "chatcmpl-3",
        "object": "chat.completion",
        "created": 1,
        "model": "qwen2.5-coder:7b",
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": "ok"},
                "finish_reason": "stop",
            }
        ],
        "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
    }
    r = client.post(
        "/v1/chat/completions",
        json={
            "model": "qwen2.5-coder:7b",
            "messages": [{"role": "user", "content": "hi"}],
        },
    )
    data = r.json()
    assert data["object"] == "chat.completion"
    assert "choices" in data
    assert data["choices"][0]["message"]["role"] == "assistant"