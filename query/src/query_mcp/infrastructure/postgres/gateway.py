"""Adaptador PostgreSQL (psycopg 3, async) de los puertos DataGateway y SavedQueryRepository.

Las lecturas corren en transacciones READ ONLY con statement_timeout local. Solo el repositorio
de consultas guardadas abre READ WRITE, y únicamente sobre query_app.saved_queries.
"""

from __future__ import annotations

import json
import logging
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import date, datetime, time
from decimal import Decimal
from typing import Any

import psycopg
from psycopg import sql
from psycopg.rows import dict_row, tuple_row
from psycopg_pool import AsyncConnectionPool, PoolTimeout

from query_mcp.domain.entities import ColumnInfo, PeekResult, SavedQuery
from query_mcp.domain.errors import DataSourceUnavailableError, QueryDomainError

log = logging.getLogger(__name__)


def to_jsonable(value: Any) -> Any:
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, (datetime, date, time)):
        return value.isoformat()
    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, (bytes, bytearray, memoryview)):
        return f"<{len(bytes(value))} bytes>"
    if isinstance(value, dict):
        return {str(k): to_jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [to_jsonable(v) for v in value]
    return str(value)


def build_pool(database_url: str, min_size: int, max_size: int) -> AsyncConnectionPool:
    return AsyncConnectionPool(
        conninfo=database_url,
        min_size=min_size,
        max_size=max_size,
        open=False,
        timeout=5,
        kwargs={"autocommit": True, "row_factory": dict_row, "application_name": "query-mcp"},
    )


class _Database:
    """Transacciones con traducción de errores de psycopg a errores del dominio."""

    def __init__(self, pool: AsyncConnectionPool, statement_timeout_ms: int) -> None:
        self.pool = pool
        self.timeout_ms = max(100, int(statement_timeout_ms))

    @asynccontextmanager
    async def transaction(self, read_only: bool = True) -> AsyncIterator[psycopg.AsyncConnection]:
        try:
            async with self.pool.connection() as conn:
                async with conn.transaction():
                    await conn.execute("SET TRANSACTION READ ONLY" if read_only else "SET TRANSACTION READ WRITE")
                    await conn.execute(sql.SQL("SET LOCAL statement_timeout = {}").format(sql.Literal(self.timeout_ms)))
                    yield conn
        except psycopg.errors.QueryCanceled as exc:
            raise QueryDomainError(
                f"La consulta superó el límite de {self.timeout_ms} ms. Agrega filtros o agregaciones."
            ) from exc
        except psycopg.errors.InsufficientPrivilege as exc:
            raise QueryDomainError("Sin permiso para leer ese objeto: usa solo las tablas de list_datasets.") from exc
        except (psycopg.OperationalError, PoolTimeout) as exc:
            log.warning("Base de datos no disponible: %s", exc)
            raise DataSourceUnavailableError("La base de datos no está disponible en este momento.") from exc
        except psycopg.Error as exc:
            # Errores de SQL (sintaxis, columna inexistente…): el mensaje ayuda al agente a corregirse.
            diag = getattr(exc, "diag", None)
            primary = getattr(diag, "message_primary", None) or str(exc).splitlines()[0]
            hint = getattr(diag, "message_hint", None)
            raise QueryDomainError(f"Error de SQL: {primary}" + (f" (pista: {hint})" if hint else "")) from exc


def _qualified(table: str) -> sql.Identifier:
    return sql.Identifier(*table.split(".", 1))


class PostgresGateway:
    def __init__(self, pool: AsyncConnectionPool, statement_timeout_ms: int) -> None:
        self._db = _Database(pool, statement_timeout_ms)

    async def ping(self) -> bool:
        try:
            async with self._db.transaction() as conn:
                cur = await conn.execute("SELECT 1 AS ok")
                row = await cur.fetchone()
                return bool(row and row["ok"] == 1)
        except QueryDomainError:
            return False

    async def columns(self, schema: str, name: str) -> list[ColumnInfo]:
        async with self._db.transaction() as conn:
            cur = await conn.execute(
                """
                SELECT column_name, data_type, is_nullable
                FROM information_schema.columns
                WHERE table_schema = %s AND table_name = %s
                ORDER BY ordinal_position
                """,
                (schema, name),
            )
            rows = await cur.fetchall()
        return [ColumnInfo(r["column_name"], r["data_type"], r["is_nullable"] == "YES") for r in rows]

    async def row_counts(self, tables: list[str]) -> dict[str, int]:
        if not tables:
            return {}
        parts = [
            sql.SQL("SELECT {name} AS t, count(*) AS n FROM {table}").format(name=sql.Literal(t), table=_qualified(t))
            for t in tables
        ]
        async with self._db.transaction() as conn:
            cur = await conn.execute(sql.SQL(" UNION ALL ").join(parts))
            rows = await cur.fetchall()
        return {r["t"]: int(r["n"]) for r in rows}

    async def peek(self, query: str, limit: int) -> PeekResult:
        inner = sql.SQL(query)
        async with self._db.transaction() as conn:
            cur = conn.cursor(row_factory=tuple_row)
            await cur.execute(sql.SQL("SELECT * FROM ({}) AS q LIMIT {}").format(inner, sql.Literal(limit)))
            rows = await cur.fetchall()
            columns = tuple(
                ColumnInfo(d.name, self._type_name(conn, d.type_code)) for d in (cur.description or [])
            )
            await cur.execute(sql.SQL("SELECT count(*) FROM ({}) AS q").format(inner))
            total = (await cur.fetchone())[0]
        return PeekResult(
            columns=columns,
            rows=tuple(tuple(to_jsonable(v) for v in r) for r in rows),
            total_rows=int(total),
        )

    async def page(self, query: str, order_by_all: bool, column_count: int, offset: int, limit: int) -> list[tuple[Any, ...]]:
        order = sql.SQL("")
        if order_by_all and column_count > 0:
            positions = sql.SQL(", ").join(sql.SQL(str(i)) for i in range(1, column_count + 1))
            order = sql.SQL(" ORDER BY {}").format(positions)
        statement = sql.SQL("SELECT * FROM ({inner}) AS q{order} LIMIT {limit} OFFSET {offset}").format(
            inner=sql.SQL(query), order=order, limit=sql.Literal(limit), offset=sql.Literal(offset)
        )
        async with self._db.transaction() as conn:
            cur = conn.cursor(row_factory=tuple_row)
            await cur.execute(statement)
            rows = await cur.fetchall()
        return [tuple(to_jsonable(v) for v in r) for r in rows]

    @staticmethod
    def _type_name(conn: psycopg.AsyncConnection, oid: int) -> str:
        info = conn.adapters.types.get(oid)
        return info.name if info else f"oid:{oid}"


class PostgresSavedQueryRepository:
    def __init__(self, pool: AsyncConnectionPool, statement_timeout_ms: int) -> None:
        self._db = _Database(pool, statement_timeout_ms)

    async def add(self, query: SavedQuery) -> None:
        async with self._db.transaction(read_only=False) as conn:
            await conn.execute(
                """
                INSERT INTO query_app.saved_queries
                    (id, title, description, sql, columns, total_rows, order_by_all, created_at, expires_at)
                VALUES (%s, %s, %s, %s, %s::jsonb, %s, %s, %s, %s)
                """,
                (
                    query.id,
                    query.title,
                    query.description,
                    query.sql,
                    json.dumps([{"name": c.name, "type": c.data_type} for c in query.columns]),
                    query.total_rows,
                    query.order_by_all,
                    query.created_at,
                    query.expires_at,
                ),
            )

    async def get(self, query_id: uuid.UUID) -> SavedQuery | None:
        async with self._db.transaction() as conn:
            cur = await conn.execute(
                "SELECT * FROM query_app.saved_queries WHERE id = %s AND expires_at > now()", (query_id,)
            )
            row = await cur.fetchone()
        if row is None:
            return None
        return SavedQuery(
            id=row["id"],
            title=row["title"],
            description=row["description"],
            sql=row["sql"],
            columns=tuple(ColumnInfo(c["name"], c["type"]) for c in row["columns"]),
            total_rows=int(row["total_rows"]),
            order_by_all=row["order_by_all"],
            created_at=row["created_at"],
            expires_at=row["expires_at"],
        )

    async def purge_expired(self) -> int:
        async with self._db.transaction(read_only=False) as conn:
            cur = await conn.execute("DELETE FROM query_app.saved_queries WHERE expires_at <= now()")
            return cur.rowcount
