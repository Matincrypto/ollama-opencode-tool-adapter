import json

from app.services.stream_encoder import completion_to_sse_events


def _parse_sse(events: list[str]) -> list:
    parsed = []
    for block in events:
        assert block.startswith("data: ")
        payload = block[len("data: ") :].strip()
        if payload == "[DONE]":
            parsed.append("[DONE]")
        else:
            parsed.append(json.loads(payload))
    return parsed


def test_encoder_text_stream():
    completion = {
        "id": "chatcmpl-1",
        "created": 1,
        "model": "test",
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": "Hello world"},
                "finish_reason": "stop",
            }
        ],
    }
    parsed = _parse_sse(completion_to_sse_events(completion))
    assert parsed[-1] == "[DONE]"
    deltas = [c["choices"][0].get("delta", {}) for c in parsed if c != "[DONE]" and c.get("choices")]
    content = "".join(d.get("content", "") for d in deltas)
    assert content == "Hello world"
    finish = [c for c in parsed if c != "[DONE]" and c["choices"][0].get("finish_reason")]
    assert finish[-1]["choices"][0]["finish_reason"] == "stop"


def test_encoder_tool_call_stream():
    completion = {
        "id": "chatcmpl-2",
        "model": "test",
        "choices": [
            {
                "index": 0,
                "message": {
                    "role": "assistant",
                    "content": None,
                    "tool_calls": [
                        {
                            "id": "call_test123",
                            "type": "function",
                            "function": {
                                "name": "get_weather",
                                "arguments": '{"city":"Tehran"}',
                            },
                        }
                    ],
                },
                "finish_reason": "tool_calls",
            }
        ],
    }
    parsed = _parse_sse(completion_to_sse_events(completion))
    tool_deltas = []
    for chunk in parsed:
        if chunk == "[DONE]" or not chunk.get("choices"):
            continue
        delta = chunk["choices"][0].get("delta", {})
        if delta.get("tool_calls"):
            tool_deltas.append(delta["tool_calls"][0])
    assert tool_deltas[0]["id"] == "call_test123"
    assert tool_deltas[0]["function"]["name"] == "get_weather"
    args = "".join(
        tc.get("function", {}).get("arguments", "")
        for tc in tool_deltas
        if "function" in tc
    )
    assert json.loads(args) == {"city": "Tehran"}
    finish = [c for c in parsed if c != "[DONE]" and c["choices"][0].get("finish_reason")]
    assert finish[-1]["choices"][0]["finish_reason"] == "tool_calls"