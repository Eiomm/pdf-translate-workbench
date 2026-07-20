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
        self._cached_models: list[str] | None = None
        self._cached_at = 0.0

    def list_models(self, api_key: str) -> list[str]:
        if self._cached_models is not None and self.clock() - self._cached_at < self.ttl_seconds:
            return self._cached_models
        try:
            response = self.client.get(MODELS_URL, headers={"Authorization": f"Bearer {api_key}"})
            response.raise_for_status()
            models = sorted(
                {item["id"] for item in response.json().get("data", []) if item.get("id")}
            )
        except (httpx.HTTPError, KeyError, TypeError, ValueError):
            return [DEFAULT_MODEL]
        self._cached_models = models or [DEFAULT_MODEL]
        self._cached_at = self.clock()
        return self._cached_models
