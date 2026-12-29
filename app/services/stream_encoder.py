"""Convert a complete chat completion into OpenAI-compatible SSE chunks."""

from __future__ import annotations

import json
from typing import Any, Iterator

_CONTENT_CHUNK_SIZE = 24
_ARGUMENTS_CHUNK_SIZE = 12


def _base_chunk(completion: dict[str, Any], choice_index: int) -> dict[str, Any]:
    return {
        "id": completion.get("id", "chatcmpl-adapter"),
        "object": "chat.completion.chunk",
        "created": completion.get("created", 0),
        "model": completion.get("model", ""),
        "choices": [
            {
                "index": choice_index,
                "delta": {},
                "finish_reason": None,
            }
        ],
    }


def _format_sse(data: dict[str, Any] | str) -> str:
    if isinstance(data, str):
        payload = data
    else:
        payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    return f"data: {payload}\n\n"


def _iter_text_slices(text: str, size: int) -> Iterator[str]:
    for i in range(0, len(text), size):
        yield text[i : i + size]


def _encode_choice_message(
    completion: dict[str, Any],
    choice: dict[str, Any],
) -> list[str]:
    lines: list[str] = []
    choice_index = choice.get("index", 0)
    message = choice.get("message")
    if not isinstance(message, dict):
        finish = dict(_base_chunk(completion, choice_index))
        finish["choices"][0]["finish_reason"] = choice.get("finish_reason") or "stop"
        lines.append(_format_sse(finish))
        return lines

    finish_reason = choice.get("finish_reason") or "stop"
    tool_calls = message.get("tool_calls")
    content = message.get("content")

    role_chunk = _base_chunk(completion, choice_index)
    role_chunk["choices"][0]["delta"] = {"role": "assistant"}
    lines.append(_format_sse(role_chunk))

    if isinstance(tool_calls, list) and tool_calls:
        for idx, call in enumerate(tool_calls):
            if not isinstance(call, dict):
                continue
            fn = call.get("function") if isinstance(call.get("function"), dict) else {}
            name = fn.get("name", "")
            call_id = call.get("id", "")
            arguments = fn.get("arguments", "")
            if not isinstance(arguments, str):
                arguments = json.dumps(arguments, ensure_ascii=False, separators=(",", ":"))

            header = _base_chunk(completion, choice_index)
            header["choices"][0]["delta"] = {
                "tool_calls": [
                    {
                        "index": idx,
                        "id": call_id,
                        "type": call.get("type", "function"),
                        "function": {"name": name, "arguments": ""},
                    }
                ]
            }
            lines.append(_format_sse(header))

            for piece in _iter_text_slices(arguments, _ARGUMENTS_CHUNK_SIZE):
                arg_chunk = _base_chunk(completion, choice_index)
                arg_chunk["choices"][0]["delta"] = {
                    "tool_calls": [
                        {
                            "index": idx,
                            "function": {"arguments": piece},
                        }
                    ]
                }
                lines.append(_format_sse(arg_chunk))

        if finish_reason == "stop":
            finish_reason = "tool_calls"
    elif isinstance(content, str) and content:
        for piece in _iter_text_slices(content, _CONTENT_CHUNK_SIZE):
            text_chunk = _base_chunk(completion, choice_index)
            text_chunk["choices"][0]["delta"] = {"content": piece}
            lines.append(_format_sse(text_chunk))

    final = _base_chunk(completion, choice_index)
    final["choices"][0]["delta"] = {}
    final["choices"][0]["finish_reason"] = finish_reason
    lines.append(_format_sse(final))
    return lines


def completion_to_sse_events(completion: dict[str, Any]) -> list[str]:
    """Return SSE event strings (including trailing [DONE])."""
    events: list[str] = []
    choices = completion.get("choices")
    if not isinstance(choices, list) or not choices:
        empty = {
            "id": completion.get("id", "chatcmpl-adapter"),
            "object": "chat.completion.chunk",
            "created": completion.get("created", 0),
            "model": completion.get("model", ""),
            "choices": [
                {
                    "index": 0,
                    "delta": {},
                    "finish_reason": "stop",
                }
            ],
        }
        events.append(_format_sse(empty))
    else:
        for choice in choices:
            if isinstance(choice, dict):
                events.extend(_encode_choice_message(completion, choice))

    usage = completion.get("usage")
    if isinstance(usage, dict):
        usage_chunk = {
            "id": completion.get("id", "chatcmpl-adapter"),
            "object": "chat.completion.chunk",
            "created": completion.get("created", 0),
            "model": completion.get("model", ""),
            "choices": [],
            "usage": usage,
        }
        events.append(_format_sse(usage_chunk))

    events.append(_format_sse("[DONE]"))
    return events


async def sse_async_generator(events: list[str]):
    for event in events:
        yield event