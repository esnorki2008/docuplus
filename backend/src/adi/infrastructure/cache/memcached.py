"""Adaptador de memcached para el caché de respuestas del agente (pymemcache, en un hilo)."""
from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

from pymemcache.client.base import Client

log = logging.getLogger(__name__)


class MemcachedResponseCache:
    def __init__(self, server: str) -> None:
        host, _, port = server.partition(":")
        self._client = Client((host, int(port or 11211)), connect_timeout=0.5, timeout=0.5,
                              no_delay=True, default_noreply=False)

    async def get(self, key: str) -> Any | None:
        try:
            raw = await asyncio.to_thread(self._client.get, key)
            return json.loads(raw) if raw else None
        except Exception as exc:  # noqa: BLE001 - caché caído = como si no hubiera caché
            log.warning("memcached get falló: %s", exc)
            return None

    async def set(self, key: str, value: Any, ttl: int) -> None:
        try:
            data = json.dumps(value, ensure_ascii=False, default=str).encode()
            if len(data) < 900_000:  # límite de 1 MB por ítem de memcached
                await asyncio.to_thread(self._client.set, key, data, ttl)
        except Exception as exc:  # noqa: BLE001
            log.warning("memcached set falló: %s", exc)


class NullResponseCache:
    """Sin caché (MEMCACHED_URL vacío)."""

    async def get(self, key: str) -> Any | None:
        return None

    async def set(self, key: str, value: Any, ttl: int) -> None:
        return None
