"""Server-side SiliconFlow model discovery with a short in-memory cache."""

from __future__ import annotations

import time
from typing import Any

import httpx

from .settings_store import DEFAULT_MODEL

MODELS_URL = "https://api.siliconflow.cn/v1/models"


class ModelCatalog:
    def __init__(self, client: Any | None = None, clock=time.monotonic, ttl_seconds: float = 600):
        self.client = client or httpx.Client(timeout=10.0)
        self.clock = clock
        self.ttl_seconds = ttl_seconds
        self._cache: dict[str, tuple[list[str], float]] = {}

    def list_models(self, profile_id: str, api_key: str | None = None, force: bool = False) -> list[str]:
        if api_key is None:
            api_key = profile_id
            profile_id = "legacy-default"
        cached = self._cache.get(profile_id)
        if not force and cached is not None and self.clock() - cached[1] < self.ttl_seconds:
            return cached[0]
        try:
            models = self._fetch_models(api_key)
        except (httpx.HTTPError, KeyError, TypeError, ValueError):
            return cached[0] if cached else [DEFAULT_MODEL]
        result = models or [DEFAULT_MODEL]
        self._cache[profile_id] = (result, self.clock())
        return result

    def refresh(self, profile_id: str, api_key: str) -> list[str]:
        return self.list_models(profile_id, api_key, force=True)

    def check_connection(self, profile_id: str, api_key: str) -> list[str]:
        try:
            models = self._fetch_models(api_key)
        except (httpx.HTTPError, KeyError, TypeError, ValueError) as error:
            raise RuntimeError("无法连接 SiliconFlow，请检查 API Key 与网络。") from error
        result = models or [DEFAULT_MODEL]
        self._cache[profile_id] = (result, self.clock())
        return result

    def _fetch_models(self, api_key: str) -> list[str]:
        response = self.client.get(MODELS_URL, headers={"Authorization": f"Bearer {api_key}"})
        response.raise_for_status()
        return sorted({item["id"] for item in response.json().get("data", []) if item.get("id")})
