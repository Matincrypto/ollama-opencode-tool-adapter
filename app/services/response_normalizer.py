"""Normalize Ollama assistant messages to OpenAI-compatible tool_calls."""

from __future__ import annotations

import logging
import uuid
from typing import Any

from app.services.tool_detector import detect_tool_calls_in_content
from app.validators.tool_validator import ValidationResult, build_tool_registry, validate_tool_call

logger = logging.getLogger(__name__)


def _new_tool_call_id() -> str:
    return f"call_{uuid.uuid4().hex[:24]}"


def _has_structured_tool_calls(message: dict[str, Any]) -> bool:
    tc = message.get("tool_calls")
    return isinstance(tc, list) and len(tc) > 0


def normalize_assistant_message(
    message: dict[str, Any],
    tools: list[dict[str, Any]] | None,
    *,
    request_id: str,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """
    Returns (normalized_message, meta) where meta has detection/validation details for logging.
    """
    meta: dict[str, Any] = {
        "request_id": request_id,
        "action": "passthrough",
        "detection_kind": "none",
        "validated_calls": [],
        "rejected": [],
    }

    if not isinstance(message, dict):
        return message, meta

    if _has_structured_tool_calls(message):
        meta["action"] = "passthrough_upstream_tool_calls"
        return message, meta

    role = message.get("role", "assistant")
    if role != "assistant":
        meta["action"] = "passthrough_non_assistant"
        return message, meta

    content = message.get("content")
    if content is None or (isinstance(content, str) and not content.strip()):
        meta["action"] = "passthrough_empty"
        return message, meta

    if not isinstance(content, str):
        meta["action"] = "passthrough_non_string_content"
        return message, meta

    registry = build_tool_registry(tools)
    available = sorted(registry.keys())
    meta["available_tools"] = available
    if not registry:
        meta["action"] = "passthrough_no_tools_in_request"
        return message, meta

    detection = detect_tool_calls_in_content(content)
    meta["detection_kind"] = detection.kind
    if detection.kind == "none":
        meta["action"] = "passthrough_not_tool_json"
        return message, meta

    validated: list[tuple[str, ValidationResult]] = []
    for call in detection.calls:
        result = validate_tool_call(call.name, call.arguments, registry)
        validated.append((call.name, result))
        if result.ok:
            meta["validated_calls"].append(call.name)
        else:
            meta["rejected"].append({"tool": call.name, "reason": result.reason})

    ok_results = [(name, res) for name, res in validated if res.ok]
    if not ok_results:
        meta["action"] = "passthrough_validation_failed"
        return message, meta

    tool_calls: list[dict[str, Any]] = []
    for name, res in ok_results:
        tool_calls.append(
            {
                "id": _new_tool_call_id(),
                "type": "function",
                "function": {
                    "name": name,
                    "arguments": res.arguments_json,
                },
            }
        )

    if detection.kind == "multiple" and len(ok_results) < len(detection.calls):
        # Mixed valid/invalid in array: only normalize if all items validated
        meta["action"] = "passthrough_partial_array_invalid"
        return message, meta

    normalized: dict[str, Any] = dict(message)
    normalized["content"] = None
    normalized["tool_calls"] = tool_calls
    meta["action"] = "normalized"
    return normalized, meta


def normalize_chat_completion_response(
    body: dict[str, Any],
    tools: list[dict[str, Any]] | None,
    *,
    request_id: str,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Normalize all choices; returns (body, per-choice meta list)."""
    if not isinstance(body, dict):
        return body, []

    choices = body.get("choices")
    if not isinstance(choices, list):
        return body, []

    metas: list[dict[str, Any]] = []
    new_choices: list[dict[str, Any]] = []
    for choice in choices:
        if not isinstance(choice, dict):
            new_choices.append(choice)
            metas.append({})
            continue
        msg = choice.get("message")
        if not isinstance(msg, dict):
            new_choices.append(choice)
            metas.append({})
            continue
        normalized_msg, meta = normalize_assistant_message(
            msg, tools, request_id=request_id
        )
        new_choice = dict(choice)
        new_choice["message"] = normalized_msg
        if normalized_msg.get("tool_calls") and new_choice.get("finish_reason") == "stop":
            new_choice["finish_reason"] = "tool_calls"
        new_choices.append(new_choice)
        metas.append(meta)

    out = dict(body)
    out["choices"] = new_choices
    return out, metas