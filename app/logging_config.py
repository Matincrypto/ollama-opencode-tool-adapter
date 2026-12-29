"""Logging helpers so structured request metadata appears in stdout."""

from __future__ import annotations

import json
import logging
from typing import Any

_STRUCTURED_KEYS = (
    "request_id",
    "model",
    "stream",
    "action",
    "detection_kind",
    "validated_calls",
    "rejected",
    "available_tools",
    "upstream_status",
    "tools",
    "ollama_base_url",
    "adapter_port",
    "debug",
    "path",
    "status",
    "error",
    "tools_supplied",
)


class StructuredExtraFormatter(logging.Formatter):
    """Append selected LogRecord.extra fields to the human-readable line."""

    def format(self, record: logging.LogRecord) -> str:
        base = super().format(record)
        extras: dict[str, Any] = {}
        for key in _STRUCTURED_KEYS:
            if hasattr(record, key):
                value = getattr(record, key)
                if value is not None and value != "" and value != []:
                    extras[key] = value
        if not extras:
            return base
        try:
            suffix = json.dumps(extras, ensure_ascii=False, default=str)
        except (TypeError, ValueError):
            suffix = str(extras)
        return f"{base} | {suffix}"


def log_normalization_summary(
    logger: logging.Logger,
    *,
    request_id: str,
    model: str,
    meta: dict[str, Any],
) -> None:
    logger.info(
        "tool normalization result",
        extra={
            "request_id": request_id,
            "model": model,
            "action": meta.get("action"),
            "detection_kind": meta.get("detection_kind"),
            "validated_calls": meta.get("validated_calls"),
            "rejected": meta.get("rejected"),
            "available_tools": meta.get("available_tools"),
        },
    )