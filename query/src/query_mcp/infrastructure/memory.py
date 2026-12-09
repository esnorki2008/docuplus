"""Repositorio en memoria de consultas guardadas: para pruebas y desarrollo sin base de datos."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from uuid import UUID

from query_mcp.domain.entities import SavedQuery


class InMemorySavedQueryRepository:
    def __init__(self, clock: Callable[[], datetime] = lambda: datetime.now(UTC)) -> None:
        self._items: dict[UUID, SavedQuery] = {}
        self._clock = clock

    async def add(self, query: SavedQuery) -> None:
        self._items[query.id] = query

    async def get(self, query_id: UUID) -> SavedQuery | None:
        saved = self._items.get(query_id)
        return saved if saved and saved.expires_at > self._clock() else None

    async def purge_expired(self) -> int:
        now = self._clock()
        expired = [k for k, v in self._items.items() if v.expires_at <= now]
        for key in expired:
            del self._items[key]
        return len(expired)
