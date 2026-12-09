"""Entidades del dominio. Sin dependencias externas: ni FastAPI, ni MCP, ni psycopg."""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Any
from uuid import UUID


class TableKind(str, Enum):
    """Cómo guarda los datos una tabla o vista."""

    VIEW = "view"  # vista plana lista para unir (preferida para el agente)
    RELATIONAL = "relational"  # tabla normal de miguate
    CONDENSED = "condensed"  # (name, data JSONB) de miguate: usar mejor su vista plana
    META = "meta"  # auditoría, metadatos o snapshots


@dataclass(frozen=True, slots=True)
class TableDescriptor:
    """Una tabla o vista que el agente puede consultar, con lo que necesita saber para usarla bien."""

    table: str  # nombre calificado: public.stations, query_views.births_department
    dataset: str
    kind: TableKind
    description: str
    source: str
    join_keys: tuple[str, ...] = ()
    notes: str = ""

    @property
    def schema(self) -> str:
        return self.table.split(".", 1)[0]

    @property
    def name(self) -> str:
        return self.table.split(".", 1)[1]


@dataclass(frozen=True, slots=True)
class Relationship:
    """Cómo se unen dos tablas o vistas."""

    left: str
    right: str
    on: str
    description: str


@dataclass(frozen=True, slots=True)
class ColumnInfo:
    name: str
    data_type: str
    nullable: bool = True


@dataclass(frozen=True, slots=True)
class PeekResult:
    """Lo que devuelve la base para una muestra: columnas con tipo, pocas filas y el total."""

    columns: tuple[ColumnInfo, ...]
    rows: tuple[tuple[Any, ...], ...]
    total_rows: int


@dataclass(frozen=True, slots=True)
class PeekReport:
    """Muestra revisada que ve el agente: nunca trae la tabla completa."""

    columns: tuple[ColumnInfo, ...]
    sample: tuple[tuple[Any, ...], ...]
    total_rows: int
    order_by_all: bool
    warnings: tuple[str, ...]
    ready_to_save: bool


@dataclass(frozen=True, slots=True)
class SavedQuery:
    """Consulta validada por el agente; el backend la pagina por su id."""

    id: UUID
    title: str
    description: str
    sql: str
    columns: tuple[ColumnInfo, ...]
    total_rows: int
    order_by_all: bool
    created_at: datetime
    expires_at: datetime


@dataclass(frozen=True, slots=True)
class ResultPage:
    query: SavedQuery
    page: int
    page_size: int
    rows: tuple[tuple[Any, ...], ...]

    @property
    def total_pages(self) -> int:
        return max(1, math.ceil(self.query.total_rows / self.page_size))

    @property
    def has_next(self) -> bool:
        return self.page * self.page_size < self.query.total_rows
