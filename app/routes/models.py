from __future__ import annotations

import logging

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from app.config import get_settings
from app.services.ollama_client import OllamaClient, OllamaClientError

router = APIRouter()
logger = logging.getLogger(__name__)


@router.get("/v1/models")
async def list_models(request: Request) -> JSONResponse:
    request_id = getattr(request.state, "request_id", "unknown")
    settings = get_settings()
    client = OllamaClient(settings)
    try:
        data = await client.list_models(request_id=request_id)
    except OllamaClientError as exc:
        status = exc.status_code or 502
        return JSONResponse(
            status_code=status,
            content={
                "error": {
                    "message": str(exc),
                    "type": "upstream_error",
                }
            },
        )

    logger.info(
        "models listed",
        extra={"request_id": request_id, "upstream_status": 200},
    )
    return JSONResponse(content=data)