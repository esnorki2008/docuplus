"""Doble de prueba del puerto DataGateway: un resultado fijo de 250 filas, sin base de datos."""

from __future__ import annotations

from typing import Any

from query_mcp.domain.entities import ColumnInfo, PeekResult

ROWS = [(f"DEPTO {i:03d}", 2024, 1000 + i) for i in range(250)]
COLUMNS = (ColumnInfo("departamento", "text"), ColumnInfo("year", "int4"), ColumnInfo("births", "int8"))


class FakeGateway:
    def __init__(self, healthy: bool = True) -> None:
        self.healthy = healthy
        self.page_calls: list[dict[str, Any]] = []

    async def ping(self) -> bool:
        return self.healthy

    async def columns(self, schema: str, name: str) -> list[ColumnInfo]:
        return list(COLUMNS)

    async def row_counts(self, tables: list[str]) -> dict[str, int]:
        return {t: 5 for t in tables}

    async def peek(self, sql: str, limit: int) -> PeekResult:
        if "duplicada" in sql:
            cols = (ColumnInfo("departamento", "text"), ColumnInfo("departamento", "text"))
            return PeekResult(cols, (("A", "A"),), 1)
        if "vacia" in sql:
            return PeekResult(COLUMNS, (), 0)
        if "largo" in sql:
            return PeekResult((ColumnInfo("data", "jsonb"),), (({"k": "x" * 500},),), 1)
        return PeekResult(COLUMNS, tuple(ROWS[:limit]), len(ROWS))

    async def page(self, sql: str, order_by_all: bool, column_count: int, offset: int, limit: int):
        self.page_calls.append({"sql": sql, "order_by_all": order_by_all, "offset": offset, "limit": limit})
        return ROWS[offset : offset + limit]
