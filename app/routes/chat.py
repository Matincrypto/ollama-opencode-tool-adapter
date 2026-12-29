from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, StreamingResponse

from app.config import get_settings
from app.services.ollama_client import OllamaClient, OllamaClientError
from app.logging_config import log_normalization_summary
from app.services.response_normalizer import normalize_chat_completion_response
from app.services.stream_encoder import completion_to_sse_events, sse_async_generator

router = APIRouter()
logger = logging.getLogger(__name__)


def _ollama_error_response(
    exc: OllamaClientError,
    *,
    debug: bool,
) -> JSONResponse:
    status = exc.status_code or 502
    content: dict[str, Any] = {
        "error": {
            "message": str(exc),
            "type": "upstream_error",
        }
    }
    if debug and exc.body is not None:
        content["error"]["upstream_body"] = exc.body
    return JSONResponse(status_code=status, content=content)


def _log_completion_metas(
    metas: list[dict[str, Any]],
    *,
    request_id: str,
    model_name: str,
    stream: bool,
    tools_supplied: bool,
) -> None:
    for meta in metas:
        if meta:
            log_normalization_summary(
                logger,
                request_id=request_id,
                model=model_name,
                meta=meta,
            )
        logger.info(
            "chat completion processed",
            extra={
                "request_id": request_id,
                "model": model_name,
                "stream": stream,
                "action": meta.get("action") if meta else "no_choice_meta",
                "detection_kind": meta.get("detection_kind") if meta else None,
                "validated_calls": meta.get("validated_calls") if meta else None,
                "rejected": meta.get("rejected") if meta else None,
                "available_tools": meta.get("available_tools") if meta else None,
                "tools_supplied": tools_supplied,
                "upstream_status": 200,
            },
        )


@router.post("/v1/chat/completions")
async def chat_completions(request: Request):
    request_id = getattr(request.state, "request_id", "unknown")
    settings = get_settings()

    try:
        body: dict[str, Any] = await request.json()
    except Exception:
        return JSONResponse(
            status_code=400,
            content={
                "error": {
                    "message": "Request body must be valid JSON",
                    "type": "invalid_request_error",
                }
            },
        )

    want_stream = body.get("stream") is True
    payload = dict(body)
    payload["stream"] = False
    if not payload.get("model"):
        payload["model"] = settings.default_model

    if settings.ollama_keep_alive and "keep_alive" not in payload:
        raw = settings.ollama_keep_alive.strip()
        if raw.lstrip("-").isdigit():
            payload["keep_alive"] = int(raw)
        else:
            payload["keep_alive"] = raw

    tools = body.get("tools") if isinstance(body.get("tools"), list) else None

    client = OllamaClient(settings)
    try:
        upstream = await client.chat_completions(payload, request_id=request_id)
    except OllamaClientError as exc:
        return _ollama_error_response(exc, debug=settings.debug)

    normalized, metas = normalize_chat_completion_response(
        upstream,
        tools,
        request_id=request_id,
    )

    model_name = payload.get("model", settings.default_model)
    _log_completion_metas(
        metas,
        request_id=request_id,
        model_name=model_name,
        stream=want_stream,
        tools_supplied=bool(tools),
    )

    if not want_stream:
        return JSONResponse(content=normalized)

    events = completion_to_sse_events(normalized)
    return StreamingResponse(
        sse_async_generator(events),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Request-ID": request_id,
        },
    )