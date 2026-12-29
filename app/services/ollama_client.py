"""HTTP client for Ollama OpenAI-compatible API."""

from __future__ import annotations

import logging
from typing import Any

import httpx

from app.config import Settings

logger = logging.getLogger(__name__)


class OllamaClientError(Exception):
    def __init__(self, message: str, *, status_code: int | None = None, body: Any = None):
        super().__init__(message)
        self.status_code = status_code
        self.body = body


class OllamaClient:
    def __init__(self, settings: Settings):
        self._settings = settings
        self._base = settings.ollama_v1_base

    def _client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            base_url=self._base,
            timeout=httpx.Timeout(self._settings.request_timeout),
        )

    async def list_models(self, *, request_id: str) -> dict[str, Any]:
        url = "/v1/models"
        try:
            async with self._client() as client:
                response = await client.get(url)
        except httpx.TimeoutException as exc:
            logger.error(
                "ollama timeout",
                extra={"request_id": request_id, "path": url},
            )
            raise OllamaClientError("Ollama request timed out") from exc
        except httpx.RequestError as exc:
            logger.error(
                "ollama connection error",
                extra={"request_id": request_id, "path": url, "error": str(exc)},
            )
            raise OllamaClientError("Unable to connect to Ollama") from exc

        if response.status_code >= 400:
            logger.error(
                "ollama models error",
                extra={
                    "request_id": request_id,
                    "status": response.status_code,
                },
            )
            raise OllamaClientError(
                f"Ollama returned HTTP {response.status_code}",
                status_code=response.status_code,
                body=_safe_json(response),
            )

        data = response.json()
        if not isinstance(data, dict):
            raise OllamaClientError("Invalid models response from Ollama")
        return data

    async def chat_completions(
        self,
        payload: dict[str, Any],
        *,
        request_id: str,
    ) -> dict[str, Any]:
        url = "/v1/chat/completions"
        try:
            async with self._client() as client:
                response = await client.post(url, json=payload)
        except httpx.TimeoutException as exc:
            logger.error(
                "ollama timeout",
                extra={"request_id": request_id, "path": url},
            )
            raise OllamaClientError("Ollama request timed out") from exc
        except httpx.RequestError as exc:
            logger.error(
                "ollama connection error",
                extra={"request_id": request_id, "path": url, "error": str(exc)},
            )
            raise OllamaClientError("Unable to connect to Ollama") from exc

        if response.status_code >= 400:
            logger.error(
                "ollama chat error",
                extra={
                    "request_id": request_id,
                    "status": response.status_code,
                },
            )
            raise OllamaClientError(
                f"Ollama returned HTTP {response.status_code}",
                status_code=response.status_code,
                body=_safe_json(response),
            )

        data = response.json()
        if not isinstance(data, dict):
            raise OllamaClientError("Invalid chat completion response from Ollama")
        return data


def _safe_json(response: httpx.Response) -> Any:
    try:
        return response.json()
    except Exception:
        return response.text[:2000]