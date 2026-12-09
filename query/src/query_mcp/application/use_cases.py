"""Casos de uso del flujo agente → backend → frontend:

1. El agente explora: ListDatasets, DescribeTable, GetRelationships.
2. El agente arma una consulta (puede unir datasets) y la revisa con PeekQuery: pocas filas,
   total y advertencias. Nunca recibe la tabla completa.
3. Si la muestra se ve bien, SaveQuery la guarda y devuelve un id.
4. El backend pide FetchPage con ese id y el frontend renderiza; el LLM no participa.
"""

from __future__ import annotations

import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from query_mcp.domain import catalog
from query_mcp.domain.entities import (
    PeekReport,
    Relationship,
    ResultPage,
    SavedQuery,
    TableDescriptor,
)
from query_mcp.domain.errors import (
    InvalidArgumentError,
    SavedQueryNotFoundError,
    UnknownTableError,
)
from query_mcp.domain.sampling import compact_value, duplicate_columns, review_sample
from query_mcp.domain.sql_guard import ensure_read_only, has_top_level_order_by

from .ports import DataGateway, SavedQueryRepository

Clock = Callable[[], datetime]


def utc_now() -> datetime:
    return datetime.now(UTC)


def _descriptor_or_raise(table: str) -> TableDescriptor:
    descriptor = catalog.find_table(table)
    if descriptor is None:
        raise UnknownTableError(table)
    return descriptor


def _parse_id(query_id: str) -> uuid.UUID:
    try:
        return uuid.UUID(str(query_id))
    except ValueError as exc:
        raise SavedQueryNotFoundError(str(query_id)) from exc


@dataclass(frozen=True, slots=True)
class Limits:
    peek_default_rows: int = 5
    peek_max_rows: int = 20
    page_default_size: int = 100
    page_max_size: int = 1000
    saved_ttl: timedelta = timedelta(hours=24)


@dataclass(slots=True)
class ListDatasets:
    gateway: DataGateway

    async def execute(self) -> list[dict[str, Any]]:
        counts = await self.gateway.row_counts(catalog.table_names())
        return [
            {
                "table": d.table,
                "dataset": d.dataset,
                "kind": d.kind.value,
                "description": d.description,
                "source": d.source,
                "rows": counts.get(d.table, 0),
                "join_keys": list(d.join_keys),
            }
            for d in catalog.CATALOG
        ]


@dataclass(slots=True)
class DescribeTable:
    gateway: DataGateway
    limits: Limits

    async def execute(self, table: str) -> dict[str, Any]:
        d = _descriptor_or_raise(table)
        columns = await self.gateway.columns(d.schema, d.name)
        # El nombre sale del catálogo (lista blanca), no del agente: es seguro interpolarlo.
        sample = await self.gateway.peek(f"SELECT * FROM {d.table}", 3)
        return {
            "table": d.table,
            "dataset": d.dataset,
            "kind": d.kind.value,
            "description": d.description,
            "source": d.source,
            "notes": d.notes,
            "rows": sample.total_rows,
            "join_keys": list(d.join_keys),
            "columns": [{"name": c.name, "type": c.data_type, "nullable": c.nullable} for c in columns],
            "sample": [[compact_value(v) for v in row] for row in sample.rows],
            "relationships": [_relationship(r) for r in catalog.relationships_for(d.table)],
        }


def _relationship(r: Relationship) -> dict[str, str]:
    return {"left": r.left, "right": r.right, "on": r.on, "use": r.description}


@dataclass(slots=True)
class GetRelationships:
    async def execute(self, table: str | None = None) -> dict[str, Any]:
        if table is not None:
            _descriptor_or_raise(table)
        return {
            "relationships": [_relationship(r) for r in catalog.relationships_for(table)],
            "conventions": list(catalog.CONVENTIONS),
            "examples": list(catalog.EXAMPLES),
        }


@dataclass(slots=True)
class PeekQuery:
    gateway: DataGateway
    limits: Limits

    async def execute(self, sql: str, sample_rows: int | None = None) -> PeekReport:
        cleaned = ensure_read_only(sql)
        n = self.limits.peek_default_rows if sample_rows is None else sample_rows
        if n < 1:
            raise InvalidArgumentError("sample_rows debe ser al menos 1.")
        n = min(n, self.limits.peek_max_rows)
        result = await self.gateway.peek(cleaned, n)
        order_by_all = not has_top_level_order_by(cleaned)
        return PeekReport(
            columns=result.columns,
            sample=tuple(tuple(compact_value(v) for v in row) for row in result.rows),
            total_rows=result.total_rows,
            order_by_all=order_by_all,
            warnings=tuple(review_sample(result.columns, result.rows, result.total_rows, order_by_all)),
            ready_to_save=result.total_rows > 0 and not duplicate_columns(result.columns),
        )


@dataclass(slots=True)
class SaveQuery:
    gateway: DataGateway
    repository: SavedQueryRepository
    limits: Limits
    clock: Clock = utc_now

    async def execute(self, sql: str, title: str, description: str = "") -> SavedQuery:
        title = (title or "").strip()
        if not title:
            raise InvalidArgumentError("title es obligatorio: es el encabezado que verá el usuario.")
        if len(title) > 200:
            raise InvalidArgumentError("title admite hasta 200 caracteres.")
        cleaned = ensure_read_only(sql)
        probe = await self.gateway.peek(cleaned, 1)
        if dups := duplicate_columns(probe.columns):
            raise InvalidArgumentError(f"Columnas con nombre repetido: {', '.join(dups)}. Ponles alias únicos.")
        order_by_all = not has_top_level_order_by(cleaned)
        # Comprueba que la consulta se puede paginar (p. ej. una columna json no se puede ordenar).
        await self.gateway.page(cleaned, order_by_all, len(probe.columns), 0, 1)

        await self.repository.purge_expired()
        now = self.clock()
        saved = SavedQuery(
            id=uuid.uuid4(),
            title=title,
            description=(description or "").strip(),
            sql=cleaned,
            columns=probe.columns,
            total_rows=probe.total_rows,
            order_by_all=order_by_all,
            created_at=now,
            expires_at=now + self.limits.saved_ttl,
        )
        await self.repository.add(saved)
        return saved


@dataclass(slots=True)
class GetSavedQuery:
    repository: SavedQueryRepository

    async def execute(self, query_id: str) -> SavedQuery:
        saved = await self.repository.get(_parse_id(query_id))
        if saved is None:
            raise SavedQueryNotFoundError(str(query_id))
        return saved


@dataclass(slots=True)
class FetchPage:
    """La «sábana» completa, por páginas. La llama el backend, nunca el agente."""

    gateway: DataGateway
    repository: SavedQueryRepository
    limits: Limits

    async def execute(self, query_id: str, page: int = 1, page_size: int | None = None) -> ResultPage:
        size = self.limits.page_default_size if page_size is None else page_size
        if page < 1:
            raise InvalidArgumentError("page empieza en 1.")
        if not 1 <= size <= self.limits.page_max_size:
            raise InvalidArgumentError(f"page_size debe estar entre 1 y {self.limits.page_max_size}.")
        saved = await GetSavedQuery(self.repository).execute(query_id)
        rows = await self.gateway.page(saved.sql, saved.order_by_all, len(saved.columns), (page - 1) * size, size)
        return ResultPage(query=saved, page=page, page_size=size, rows=tuple(tuple(r) for r in rows))


@dataclass(slots=True)
class CheckHealth:
    gateway: DataGateway

    async def execute(self) -> bool:
        return await self.gateway.ping()
