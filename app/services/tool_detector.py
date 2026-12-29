"""Detect tool-call-shaped JSON inside assistant message content."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any

_TOOL_CALL_KEYS_NAME = frozenset({"name", "arguments"})
_TOOL_CALL_KEYS_TOOL = frozenset({"tool", "arguments"})


@dataclass(frozen=True)
class DetectedToolCall:
    name: str
    arguments: Any


@dataclass
class DetectionResult:
    kind: str  # none | single | multiple
    calls: list[DetectedToolCall]
    raw_text: str


_FENCE_PATTERN = re.compile(
    r"^```(?:json)?\s*\n?(.*?)\n?```\s*$",
    re.DOTALL | re.IGNORECASE,
)


def strip_markdown_fences(text: str) -> str:
    stripped = text.strip()
    match = _FENCE_PATTERN.match(stripped)
    if match:
        return match.group(1).strip()
    return stripped


def _extract_tool_name(obj: dict[str, Any]) -> str | None:
    if "name" in obj and isinstance(obj["name"], str) and obj["name"].strip():
        return obj["name"].strip()
    if "tool" in obj and isinstance(obj["tool"], str) and obj["tool"].strip():
        return obj["tool"].strip()
    return None


def _looks_like_tool_call_object(obj: dict[str, Any]) -> bool:
    """True only for recognized minimal tool-call shapes, not arbitrary JSON."""
    keys = set(obj.keys())
    if keys == _TOOL_CALL_KEYS_NAME:
        return isinstance(obj.get("name"), str) and "arguments" in obj
    if keys == _TOOL_CALL_KEYS_TOOL:
        return isinstance(obj.get("tool"), str) and "arguments" in obj
    if keys <= _TOOL_CALL_KEYS_NAME and _TOOL_CALL_KEYS_NAME <= keys:
        return isinstance(obj.get("name"), str) and "arguments" in obj
    if keys <= _TOOL_CALL_KEYS_TOOL and _TOOL_CALL_KEYS_TOOL <= keys:
        return isinstance(obj.get("tool"), str) and "arguments" in obj
    # Allow extra keys only if name/tool + arguments are present and no unrelated top-level keys dominate
    if "arguments" not in obj:
        return False
    name = _extract_tool_name(obj)
    if not name:
        return False
    # Reject common non-tool JSON shapes (generic objects with many keys)
    allowed_extra = keys - {"name", "tool", "arguments", "type", "id"}
    if len(allowed_extra) > 2:
        return False
    return True


def _unwrap_openai_function_object(obj: dict[str, Any]) -> dict[str, Any] | None:
    """Accept `{"function": {"name", "arguments"}}` (OpenAI tool_call delta shape)."""
    fn = obj.get("function")
    if not isinstance(fn, dict):
        return None
    name = fn.get("name")
    if not isinstance(name, str) or not name.strip():
        return None
    if "arguments" not in fn:
        return None
    return {"name": name.strip(), "arguments": fn.get("arguments")}


def _normalize_tool_call_candidate(obj: dict[str, Any]) -> dict[str, Any]:
    unwrapped = _unwrap_openai_function_object(obj)
    return unwrapped if unwrapped is not None else obj


def _parse_tool_call_object(obj: dict[str, Any]) -> DetectedToolCall | None:
    candidate = _normalize_tool_call_candidate(obj)
    if not _looks_like_tool_call_object(candidate):
        return None
    name = _extract_tool_name(candidate)
    if not name:
        return None
    return DetectedToolCall(name=name, arguments=candidate.get("arguments"))


def _parse_consecutive_json_values(text: str) -> list[Any] | None:
    """Parse back-to-back JSON values (NDJSON). None if extra garbage or decode error."""
    decoder = json.JSONDecoder()
    idx = 0
    length = len(text)
    values: list[Any] = []
    while idx < length:
        while idx < length and text[idx].isspace():
            idx += 1
        if idx >= length:
            break
        try:
            value, end = decoder.raw_decode(text, idx)
        except json.JSONDecodeError:
            return None
        values.append(value)
        idx = end
    return values


def _detection_from_parsed_values(
    values: list[Any],
    *,
    raw_text: str,
) -> DetectionResult:
    calls: list[DetectedToolCall] = []
    for item in values:
        if not isinstance(item, dict):
            return DetectionResult(kind="none", calls=[], raw_text=raw_text)
        call = _parse_tool_call_object(item)
        if call is None:
            return DetectionResult(kind="none", calls=[], raw_text=raw_text)
        calls.append(call)
    if not calls:
        return DetectionResult(kind="none", calls=[], raw_text=raw_text)
    if len(calls) == 1:
        return DetectionResult(kind="single", calls=calls, raw_text=raw_text)
    return DetectionResult(kind="multiple", calls=calls, raw_text=raw_text)


def _scan_embedded_json_objects(text: str) -> list[Any]:
    """Find top-level JSON objects/arrays embedded in surrounding prose."""
    decoder = json.JSONDecoder()
    idx = 0
    length = len(text)
    values: list[Any] = []
    while idx < length:
        while idx < length and text[idx].isspace():
            idx += 1
        if idx >= length:
            break
        if text[idx] not in "{[":
            next_obj = text.find("{", idx)
            next_arr = text.find("[", idx)
            candidates = [p for p in (next_obj, next_arr) if p >= 0]
            if not candidates:
                break
            idx = min(candidates)
            continue
        try:
            value, end = decoder.raw_decode(text, idx)
        except json.JSONDecodeError:
            idx += 1
            continue
        values.append(value)
        idx = end
    return values


def _detection_from_embedded_scan(text: str) -> DetectionResult | None:
    """If prose wraps tool-call JSON, detect without accepting non-tool JSON blobs."""
    values = _scan_embedded_json_objects(text)
    if not values:
        return None
    scalls: list[DetectedToolCall] = []
    for value in values:
        if isinstance(value, list):
            nested = _detection_from_parsed_values(value, raw_text=text)
            if nested.kind == "none":
                return None
            scalls.extend(nested.calls)
            continue
        if not isinstance(value, dict):
            return None
        call = _parse_tool_call_object(value)
        if call is None:
            return None
        scalls.append(call)
    if not scalls:
        return None
    if len(scalls) == 1:
        return DetectionResult(kind="single", calls=scalls, raw_text=text)
    return DetectionResult(kind="multiple", calls=scalls, raw_text=text)


def detect_tool_calls_in_content(content: str | None) -> DetectionResult:
    if content is None:
        return DetectionResult(kind="none", calls=[], raw_text="")
    text = content.strip()
    if not text:
        return DetectionResult(kind="none", calls=[], raw_text=text)

    candidate = strip_markdown_fences(text)
    try:
        parsed = json.loads(candidate)
    except json.JSONDecodeError:
        consecutive = _parse_consecutive_json_values(candidate)
        if consecutive is not None:
            return _detection_from_parsed_values(consecutive, raw_text=text)
        embedded = _detection_from_embedded_scan(candidate)
        if embedded is not None:
            return embedded
        return DetectionResult(kind="none", calls=[], raw_text=text)

    if isinstance(parsed, list):
        return _detection_from_parsed_values(parsed, raw_text=text)

    if isinstance(parsed, dict):
        return _detection_from_parsed_values([parsed], raw_text=text)

    return DetectionResult(kind="none", calls=[], raw_text=text)