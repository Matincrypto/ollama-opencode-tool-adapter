from __future__ import annotations

import logging
import sys
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.config import get_settings
from app.logging_config import StructuredExtraFormatter
from app.routes import chat, models


def _configure_logging(debug: bool) -> None:
    level = logging.DEBUG if debug else logging.INFO
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(
        StructuredExtraFormatter(
            fmt="%(asctime)s %(levelname)s %(name)s %(message)s",
            datefmt="%Y-%m-%dT%H:%M:%S",
        )
    )
    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(level)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    _configure_logging(settings.debug)
    logging.getLogger(__name__).info(
        "adapter starting",
        extra={
            "ollama_base_url": settings.ollama_base_url,
            "adapter_port": settings.adapter_port,
            "debug": settings.debug,
        },
    )
    yield


app = FastAPI(
    title="Ollama OpenCode Tool Adapter",
    description=(
        "OpenAI-compatible `/v1/chat/completions` proxy for Ollama. "
        "Detects tool-call JSON in assistant `content`, validates against the "
        "request `tools` schemas, and returns OpenAI-style `tool_calls` so clients "
        "like OpenCode can execute tools locally. Does not run tools itself."
    ),
    version="0.2.0",
    lifespan=lifespan,
    license_info={"name": "MIT"},
)

app.include_router(models.router)
app.include_router(chat.router)


@app.middleware("http")
async def request_context_middleware(request: Request, call_next):
    request_id = request.headers.get("x-request-id") or uuid.uuid4().hex[:16]
    request.state.request_id = request_id
    response = await call_next(request)
    response.headers["x-request-id"] = request_id
    return response


@app.get("/health")
async def health() -> JSONResponse:
    return JSONResponse({"status": "ok"})