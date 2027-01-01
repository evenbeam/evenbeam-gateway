"""Ollama. Serves translated chat requests and raw Ollama API passthrough."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from contextlib import AbstractAsyncContextManager
from typing import Any

import httpx

from ..config import ProviderConfig
from ..errors import UpstreamError
from ..models import ChatMessages, ChatResult, StreamEvent
from .base import Provider
from .cloud_models import CloudModels


class OllamaProvider(Provider):
    API_PREFIX = "/api"
    FORWARDED_OPTIONS = ("temperature", "top_p", "seed")
    LOADED_TIMEOUT_S = 2.0

    def __init__(
        self, name: str, config: ProviderConfig, client: httpx.AsyncClient
    ) -> None:
        super().__init__(name, config, client)
        self.cloud = CloudModels()

    async def chat(self, model: str, request: dict[str, Any]) -> ChatResult:
        response = await self.client.post(
            self._url("/chat"), json=self._body(model, request, stream=False)
        )
        self.raise_for(response)
        data = response.json()
        return ChatResult(
            content=data.get("message", {}).get("content", ""),
            prompt_tokens=data.get("prompt_eval_count", 0) or 0,
            completion_tokens=data.get("eval_count", 0) or 0,
            finish_reason=self._finish_reason(data),
            load_s=self._load_s(data),
        )

    async def stream(
        self, model: str, request: dict[str, Any]
    ) -> AsyncIterator[StreamEvent]:
        body = self._body(model, request, stream=True)
        async with self.client.stream(
            "POST", self._url("/chat"), json=body
        ) as response:
            if response.status_code >= 400:
                await response.aread()
                self.raise_for(response)
            async for line in response.aiter_lines():
                if not line.strip():
                    continue
                chunk = json.loads(line)
                text = chunk.get("message", {}).get("content", "")
                if text:
                    yield StreamEvent(delta=text)
                if chunk.get("done"):
                    yield StreamEvent(
                        prompt_tokens=chunk.get("prompt_eval_count", 0) or 0,
                        completion_tokens=chunk.get("eval_count", 0) or 0,
                        finish_reason=self._finish_reason(chunk),
                        load_s=self._load_s(chunk),
                    )

    async def is_loaded(self, model: str) -> bool:
        """An answer from the server in a millisecond or two."""
        try:
            loaded = set(await self.list_loaded())
        except (httpx.HTTPError, UpstreamError, ValueError):
            return True  # not known: no time is taken off
        return bool(loaded & {model, f"{model}:latest"})

    async def remote_host(self, model: str) -> str | None:
        if not self.cloud.knows(model):
            try:
                await self.list_tags()
            except (httpx.HTTPError, UpstreamError, ValueError):
                # No list, so no answer either: the request itself fails.
                return None
        return CloudModels.HOST if self.cloud.holds(model) else None

    async def list_models(self) -> list[str]:
        return [model["name"] for model in await self.list_tags()]

    async def list_tags(self) -> list[dict[str, Any]]:
        """Return the raw model entries of ``/api/tags``."""
        response = await self.client.get(self._url("/tags"), timeout=10)
        self.raise_for(response)
        models = response.json().get("models", [])
        self.cloud.learn(models)
        return models

    async def list_loaded(self) -> list[str]:
        """The models that are in memory now: they answer without a wait."""
        response = await self.client.get(
            self._url("/ps"), timeout=self.LOADED_TIMEOUT_S
        )
        self.raise_for(response)
        return [str(m.get("name")) for m in response.json().get("models") or []]

    async def post_raw(
        self, path: str, body: dict[str, Any], timeout: float | None = None
    ) -> httpx.Response:
        """Send an Ollama API request unchanged and return the raw response."""
        if timeout is None:
            return await self.client.post(self._url(path), json=body)
        return await self.client.post(self._url(path), json=body, timeout=timeout)

    def open_stream(
        self, path: str, body: dict[str, Any]
    ) -> AbstractAsyncContextManager[httpx.Response]:
        """Open a streamed Ollama API request; read lines from the response."""
        return self.client.stream("POST", self._url(path), json=body)

    def _url(self, path: str) -> str:
        return f"{self.config.base_url}{self.API_PREFIX}{path}"

    def _body(
        self, model: str, request: dict[str, Any], stream: bool
    ) -> dict[str, Any]:
        body: dict[str, Any] = {
            "model": model,
            "messages": ChatMessages.normalize(request.get("messages", [])),
            "stream": stream,
            "options": self._options(request),
        }
        response_format = (request.get("response_format") or {}).get("type")
        if response_format == "json_object":
            body["format"] = "json"
        return body

    @classmethod
    def _options(cls, request: dict[str, Any]) -> dict[str, Any]:
        options = {
            name: request[name]
            for name in cls.FORWARDED_OPTIONS
            if request.get(name) is not None
        }
        if request.get("max_tokens") is not None:
            options["num_predict"] = request["max_tokens"]
        if stop := request.get("stop"):
            options["stop"] = stop if isinstance(stop, list) else [stop]
        return options

    @staticmethod
    def _load_s(data: dict[str, Any]) -> float:
        return (data.get("load_duration") or 0) / 1e9

    @staticmethod
    def _finish_reason(data: dict[str, Any]) -> str:
        return "length" if data.get("done_reason") == "length" else "stop"
