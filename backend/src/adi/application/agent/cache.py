"""Caché de respuestas del agente: la misma solicitud exacta no vuelve a pasar por el LLM.

Solo se guardan tableros exitosos: nunca errores, tiempos agotados ni rechazos (un «no hay
datos» depende de lo que haya en la base y dejaría de ser cierto al cargar datos nuevos). El TTL debe quedar por debajo de la vida de las consultas guardadas en
`query` (QUERY_SAVED_TTL_HOURS = 24 h), porque el tablero apunta a sus `query_id`.
"""
from __future__ import annotations

import hashlib
import json
from collections.abc import AsyncIterator
from typing import Any

from adi.application.agent.ports import ResponseCache
from adi.application.agent.use_cases import DashboardAgentUseCase, Event

CACHE_VERSION = "v1"  # subir si cambia el formato del tablero o el prompt de sistema
FINAL_TYPES = ("dashboard",)


def cache_key(message: str, previous: list[str] | None) -> str:
    """Solicitud exacta: mismo mensaje y mismo contexto previo (solo se recortan espacios)."""
    payload = json.dumps({"m": message.strip(), "p": [p.strip() for p in previous or []]}, ensure_ascii=False)
    return f"nero:agent:{CACHE_VERSION}:" + hashlib.sha256(payload.encode()).hexdigest()


class CachedDashboardAgent:
    def __init__(self, inner: DashboardAgentUseCase, cache: ResponseCache, ttl: int) -> None:
        self._inner = inner
        self._cache = cache
        self._ttl = ttl

    async def run(self, message: str, previous: list[str] | None = None) -> AsyncIterator[Event]:
        key = cache_key(message, previous)
        hit = await self._cache.get(key)
        if isinstance(hit, list) and hit:
            yield {"type": "step", "tool": "cache", "text": "Tablero recuperado de memoria (sin LLM)"}
            for event in hit:
                yield event
            return
        finals: list[Event] = []
        failed = False
        async for event in self._inner.run(message, previous):
            if event.get("type") in FINAL_TYPES:
                finals.append(event)
            elif event.get("type") in ("error", "refusal", "reply"):
                failed = True
            yield event
        if finals and not failed:
            await self._cache.set(key, [dict(e, cached=True) for e in finals], self._ttl)


