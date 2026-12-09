"""Puertos que la aplicación necesita del mundo exterior. La infraestructura los implementa."""

from __future__ import annotations

from typing import Any, Protocol
from uuid import UUID

from query_mcp.domain.entities import ColumnInfo, PeekResult, SavedQuery


class DataGateway(Protocol):
    """Lectura de datos. Toda consulta corre en una transacción de solo lectura con tiempo límite."""

    async def ping(self) -> bool: ...

    async def columns(self, schema: str, name: str) -> list[ColumnInfo]: ...

    async def row_counts(self, tables: list[str]) -> dict[str, int]: ...

    async def peek(self, sql: str, limit: int) -> PeekResult:
        """Primeras `limit` filas, columnas con tipo y el total de filas de la consulta."""
        ...

    async def page(self, sql: str, order_by_all: bool, column_count: int, offset: int, limit: int) -> list[tuple[Any, ...]]:
        """Una página estable de la consulta (ORDER BY propio, o por todas las columnas)."""
        ...


class SavedQueryRepository(Protocol):
    async def add(self, query: SavedQuery) -> None: ...

    async def get(self, query_id: UUID) -> SavedQuery | None:
        """None si no existe o ya caducó."""
        ...

    async def purge_expired(self) -> int: ...
