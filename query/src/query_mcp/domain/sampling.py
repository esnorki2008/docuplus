"""Reglas puras para que una muestra (peek) sea útil al agente sin llenarle el contexto."""

from __future__ import annotations

import json
from collections import Counter
from typing import Any

from .entities import ColumnInfo

MAX_TEXT_CHARS = 120
MAX_JSON_CHARS = 200
LARGE_RESULT_ROWS = 50_000


def compact_value(value: Any) -> Any:
    """Recorta textos y JSON largos: el agente necesita ver la forma del dato, no todo el dato."""
    if isinstance(value, str) and len(value) > MAX_TEXT_CHARS:
        return f"{value[:MAX_TEXT_CHARS]}… (+{len(value) - MAX_TEXT_CHARS} caracteres)"
    if isinstance(value, (dict, list)):
        raw = json.dumps(value, ensure_ascii=False, default=str)
        if len(raw) > MAX_JSON_CHARS:
            kind = "objeto" if isinstance(value, dict) else f"arreglo de {len(value)}"
            return f"<JSON {kind}, {len(raw)} caracteres> {raw[:MAX_JSON_CHARS]}…"
    return value


def duplicate_columns(columns: tuple[ColumnInfo, ...]) -> list[str]:
    counts = Counter(c.name for c in columns)
    return sorted(name for name, n in counts.items() if n > 1)


def review_sample(
    columns: tuple[ColumnInfo, ...],
    rows: tuple[tuple[Any, ...], ...],
    total_rows: int,
    order_by_all: bool,
) -> list[str]:
    """Advertencias para que el agente decida si la consulta está lista para guardarse."""
    warnings: list[str] = []
    if dups := duplicate_columns(columns):
        warnings.append(f"Columnas con nombre repetido: {', '.join(dups)}. Ponles alias únicos (save_query las rechaza).")
    if total_rows == 0:
        warnings.append("La consulta no devuelve filas: revisa filtros, mayúsculas sin tildes y llaves del JOIN.")
    if total_rows > LARGE_RESULT_ROWS:
        warnings.append(f"{total_rows:,} filas: considera agregar (GROUP BY) o filtrar antes de mostrarlo.")
    if order_by_all and total_rows > 1:
        warnings.append("Sin ORDER BY propio: el backend paginará ordenando por todas las columnas, de izquierda a derecha.")
    if rows:
        for index, column in enumerate(columns):
            if all(row[index] is None for row in rows):
                warnings.append(f"La columna '{column.name}' viene vacía (NULL) en toda la muestra: ¿JOIN o llave incorrecta?")
    return warnings
