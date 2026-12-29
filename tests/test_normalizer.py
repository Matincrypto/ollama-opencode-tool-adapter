import json

import pytest

from app.services.response_normalizer import normalize_assistant_message, normalize_chat_completion_response

TOOLS = [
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
    },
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


def test_convert_plain_json_tool_call():
    msg = {
        "role": "assistant",
        "content": '{"name":"get_weather","arguments":{"city":"Tehran"}}',
    }
    out, meta = normalize_assistant_message(msg, TOOLS, request_id="t1")
    assert meta["action"] == "normalized"
    assert out["content"] is None
    assert len(out["tool_calls"]) == 1
    assert out["tool_calls"][0]["type"] == "function"
    assert out["tool_calls"][0]["function"]["name"] == "get_weather"
    args = json.loads(out["tool_calls"][0]["function"]["arguments"])
    assert args == {"city": "Tehran"}


def test_preserve_normal_text():
    msg = {"role": "assistant", "content": "The weather is sunny."}
    out, meta = normalize_assistant_message(msg, TOOLS, request_id="t2")
    assert meta["action"] == "passthrough_not_tool_json"
    assert out["content"] == "The weather is sunny."
    assert "tool_calls" not in out or not out.get("tool_calls")


def test_reject_unknown_tool():
    msg = {
        "role": "assistant",
        "content": '{"name":"delete_all","arguments":{"ok":true}}',
    }
    out, meta = normalize_assistant_message(msg, TOOLS, request_id="t3")
    assert meta["action"] == "passthrough_validation_failed"
    assert out["content"] == msg["content"]


def test_schema_validation_failure():
    msg = {
        "role": "assistant",
        "content": '{"name":"get_weather","arguments":{"city":123}}',
    }
    out, meta = normalize_assistant_message(msg, TOOLS, request_id="t4")
    assert meta["action"] == "passthrough_validation_failed"


def test_multiple_tool_calls():
    msg = {
        "role": "assistant",
        "content": json.dumps(
            [
                {"name": "glob", "arguments": {"pattern": "**/*"}},
                {"name": "get_weather", "arguments": {"city": "Tehran"}},
            ]
        ),
    }
    out, meta = normalize_assistant_message(msg, TOOLS, request_id="t5")
    assert meta["action"] == "normalized"
    assert len(out["tool_calls"]) == 2


def test_consecutive_ndjson_two_tool_calls():
    msg = {
        "role": "assistant",
        "content": (
            '{"name": "glob", "arguments": {"pattern": "**/*.php", "path": "."}}\n'
            '{"name": "read", "arguments": {"path": "composer.json"}}'
        ),
    }
    out, meta = normalize_assistant_message(msg, TOOLS, request_id="t5b")
    assert meta["action"] == "normalized"
    assert out["content"] is None
    assert len(out["tool_calls"]) == 2
    names = [tc["function"]["name"] for tc in out["tool_calls"]]
    assert names == ["glob", "read"]
    assert len({tc["id"] for tc in out["tool_calls"]}) == 2


def test_consecutive_invalid_tool_name_passthrough():
    msg = {
        "role": "assistant",
        "content": (
            '{"name":"glob","arguments":{"pattern":"**/*"}}\n'
            '{"name":"unknown_tool","arguments":{}}'
        ),
    }
    out, meta = normalize_assistant_message(msg, TOOLS, request_id="t5c")
    assert meta["action"] == "passthrough_partial_array_invalid"
    assert out["content"] == msg["content"]


def test_partial_array_stays_content():
    msg = {
        "role": "assistant",
        "content": json.dumps(
            [
                {"name": "glob", "arguments": {"pattern": "**/*"}},
                {"name": "unknown_tool", "arguments": {}},
            ]
        ),
    }
    out, meta = normalize_assistant_message(msg, TOOLS, request_id="t6")
    assert meta["action"] == "passthrough_partial_array_invalid"
    assert out["content"] == msg["content"]


def test_upstream_tool_calls_passthrough():
    msg = {
        "role": "assistant",
        "content": None,
        "tool_calls": [
            {
                "id": "call_existing",
                "type": "function",
                "function": {"name": "get_weather", "arguments": '{"city":"X"}'},
            }
        ],
    }
    out, meta = normalize_assistant_message(msg, TOOLS, request_id="t7")
    assert meta["action"] == "passthrough_upstream_tool_calls"
    assert out["tool_calls"][0]["id"] == "call_existing"


def test_openai_function_wrapper_normalized():
    msg = {
        "role": "assistant",
        "content": '{"function":{"name":"get_weather","arguments":{"city":"Tehran"}}}',
    }
    out, meta = normalize_assistant_message(msg, TOOLS, request_id="t8b")
    assert meta["action"] == "normalized"
    assert out["tool_calls"][0]["function"]["name"] == "get_weather"


def test_missing_tools_in_request_keeps_content():
    msg = {
        "role": "assistant",
        "content": '{"name":"get_weather","arguments":{"city":"Tehran"}}',
    }
    out, meta = normalize_assistant_message(msg, None, request_id="t9")
    assert meta["action"] == "passthrough_no_tools_in_request"
    assert out["content"] == msg["content"]
    assert meta["available_tools"] == []


def test_chat_completion_structure():
    body = {
        "id": "chatcmpl-test",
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
    out, _ = normalize_chat_completion_response(body, TOOLS, request_id="t8")
    assert out["choices"][0]["message"]["tool_calls"]
    assert out["choices"][0]["finish_reason"] == "tool_calls"