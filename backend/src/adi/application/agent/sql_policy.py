"""Política de consultas "quirúrgicas" antes de tocar la base (además del sql_guard de query).

La base real puede tener millones de filas: el agente solo puede pedir resultados concretos y
pequeños, listos para dibujar. Se rechaza antes de llamar al MCP (sin costo para la BD):
- `SELECT *` o `tabla.*` (traer columnas de más);
- consultas sin agregación (GROUP BY / COUNT / SUM / AVG / MIN / MAX) y sin LIMIT;
- LIMIT mayor al máximo de un panel;
- catálogos del sistema, la tabla de contacto (datos personales), el esquema interno de query y
  funciones que revelan el servidor o la sesión (el agente no los necesita para graficar).
Después, si el peek o el guardado reportan más filas que MAX_PANEL_ROWS, también se rechaza.
"""
from __future__ import annotations

import re

MAX_PANEL_ROWS = 200

_STAR = re.compile(r"select\s+(distinct\s+)?\*|,\s*\*|\w+\.\*", re.I)
_AGG = re.compile(r"\bgroup\s+by\b|\b(count|sum|avg|min|max)\s*\(", re.I)
_LIMIT = re.compile(r"\blimit\s+(\d+)", re.I)
_COMMENTS = re.compile(r"--[^\n]*|/\*.*?\*/", re.S)
_INTERNAL = re.compile(
    r"\b(pg_catalog|information_schema|pg_[a-z_]+|contact_messages|query_app)\b"
    r"|\b(version|current_user|session_user|current_role|user|current_database|current_schema|"
    r"inet_(server|client)_(addr|port)|has_\w+_privilege|to_reg\w+|query_to_xml\w*|table_to_xml\w*|"
    r"cursor_to_xml\w*|database_to_xml\w*|schema_to_xml\w*|xmlparse|lo_\w+)\s*(\(|\b(?!\.))"
    r"|::\s*reg\w+",
    re.I,
)


def check_sql(sql: str) -> str | None:
    """Devuelve el motivo de rechazo (para el modelo) o None si la consulta es aceptable."""
    text = _COMMENTS.sub(" ", sql or "")
    if _INTERNAL.search(text):
        return "Consulta no permitida: usa solo las vistas query_views y las tablas de datos del catálogo."
    if _STAR.search(text):
        return "No uses SELECT * ni tabla.*: nombra solo las columnas que vas a graficar."
    limits = [int(n) for n in _LIMIT.findall(text)]
    if any(n > MAX_PANEL_ROWS for n in limits):
        return f"LIMIT máximo {MAX_PANEL_ROWS}: un panel no necesita más filas."
    if not _AGG.search(text) and not limits:
        return (f"Consulta demasiado amplia: agrega (GROUP BY con SUM/AVG/COUNT) o pon LIMIT ≤ {MAX_PANEL_ROWS}. "
                "Filtra por año/departamento para responder solo lo pedido.")
    return None


def too_many_rows(total: object) -> str | None:
    try:
        n = int(total)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None
    if n > MAX_PANEL_ROWS:
        return (f"El resultado tiene {n} filas (máximo {MAX_PANEL_ROWS} por panel). "
                "Agrega más (GROUP BY), filtra por año/departamento o usa LIMIT con ORDER BY.")
    return None
