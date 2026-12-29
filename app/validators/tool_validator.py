"""Validate tool names and arguments against request-supplied definitions."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from typing import Any

from jsonschema import Draft202012Validator
from jsonschema.exceptions import ValidationError as JsonSchemaValidationError

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ToolDefinition:
    name: str
    parameters: dict[str, Any]

    @classmethod
    def from_openai_tool(cls, tool: dict[str, Any]) -> ToolDefinition | None:
        if tool.get("type") != "function":
            return None
        fn = tool.get("function")
        if not isinstance(fn, dict):
            return None
        name = fn.get("name")
        if not isinstance(name, str) or not name.strip():
            return None
        params = fn.get("parameters")
        if params is None:
            params = {"type": "object", "properties": {}}
        if not isinstance(params, dict):
            return None
        return cls(name=name, parameters=params)


def build_tool_registry(tools: list[dict[str, Any]] | None) -> dict[str, ToolDefinition]:
    registry: dict[str, ToolDefinition] = {}
    if not tools:
        return registry
    for tool in tools:
        if not isinstance(tool, dict):
            continue
        parsed = ToolDefinition.from_openai_tool(tool)
        if parsed:
            registry[parsed.name] = parsed
    return registry


def _coerce_arguments(arguments: Any) -> tuple[dict[str, Any] | None, str | None]:
    """Return (arguments_dict, error_message)."""
    if arguments is None:
        return {}, None
    if isinstance(arguments, dict):
        return arguments, None
    if isinstance(arguments, str):
        text = arguments.strip()
        if not text:
            return {}, None
        try:
            parsed = json.loads(text)
        except json.JSONDecodeError:
            return None, "arguments is not valid JSON"
        if not isinstance(parsed, dict):
            return None, "arguments JSON must be an object"
        return parsed, None
    return None, "arguments must be an object or JSON string"


@dataclass
class ValidationResult:
    ok: bool
    reason: str = ""
    arguments_json: str = "{}"


def validate_tool_call(
    tool_name: str,
    arguments: Any,
    registry: dict[str, ToolDefinition],
) -> ValidationResult:
    if tool_name not in registry:
        return ValidationResult(ok=False, reason=f"tool not in request: {tool_name}")

    args_dict, err = _coerce_arguments(arguments)
    if err is not None:
        return ValidationResult(ok=False, reason=err)
    assert args_dict is not None

    schema = registry[tool_name].parameters
    validator = Draft202012Validator(schema)
    try:
        validator.validate(args_dict)
    except JsonSchemaValidationError as exc:
        return ValidationResult(ok=False, reason=f"schema validation failed: {exc.message}")

    arguments_json = json.dumps(args_dict, ensure_ascii=False, separators=(",", ":"))
    return ValidationResult(ok=True, arguments_json=arguments_json)