"""Tablero que arma el agente: paneles que apuntan a consultas guardadas en `query`.

El agente nunca entrega filas: entrega `query_id` + cómo dibujar cada uno. Aquí vive la regla
que impide que un panel apunte a una consulta que no se guardó en esta misma ejecución o a
columnas que no existen (así el LLM no puede inventar datos ni ids).
"""
from __future__ import annotations

import re

from dataclasses import asdict, dataclass, field
from typing import Any

CHART_TYPES = ("line", "area", "bar", "hbar", "stacked", "donut", "scatter", "table", "kpi")
CATEGORY_CHARTS = ("line", "area", "bar", "hbar", "stacked", "donut")
NUMERIC_TYPES = ("int2", "int4", "int8", "numeric", "float4", "float8", "integer", "bigint",
                 "smallint", "double precision", "real", "decimal")
MAX_PANELS = 6
TIME_NAMES = ("year", "anio", "año", "fecha", "date", "mes", "month", "periodo")


class DashboardError(ValueError):
    """Especificación de tablero inválida; el mensaje se devuelve al LLM para que la corrija."""


@dataclass(frozen=True)
class SavedQueryRef:
    """Lo que `save_query` devolvió: la única fuente de verdad para validar paneles."""

    query_id: str
    title: str
    columns: tuple[tuple[str, str], ...]  # (nombre, tipo)
    total_rows: int

    def column_type(self, name: str) -> str | None:
        return next((t for n, t in self.columns if n == name), None)

    @classmethod
    def from_tool(cls, data: dict[str, Any]) -> SavedQueryRef:
        return cls(
            query_id=str(data["query_id"]),
            title=str(data.get("title", ""))[:200],
            columns=tuple((str(c["name"]), str(c["type"])) for c in data.get("columns", [])),
            total_rows=int(data.get("total_rows", 0)),
        )


@dataclass(frozen=True)
class Panel:
    query_id: str
    title: str
    chart: str
    x: str | None
    y: str | None
    series: str | None
    unit: str
    columns: tuple[dict[str, str], ...]
    total_rows: int


@dataclass(frozen=True)
class Dashboard:
    title: str
    summary: str
    source: str
    period: str
    coverage: str
    panels: tuple[Panel, ...]
    preset: bool = False
    notes: tuple[str, ...] = field(default_factory=tuple)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


_TAGS = re.compile(r"<[^>]{0,300}>|```|`")
_MD_LINK = re.compile(r"\[([^\]]{0,200})\]\([^)]{0,500}\)")
_URL = re.compile(r"\b(?:https?://|ftp://|www\.)\S+|\b[\w-]+\.(?:com|net|org|io|xyz|ru|cn|info|biz|example)(?:/\S*)?\b", re.I)


def _text(value: Any, limit: int, *, required: bool = False, name: str = "") -> str:
    """Texto visible del tablero: sin HTML, enlaces, URLs ni código (lo escribe el LLM)."""
    raw = _MD_LINK.sub(r"\1", str(value or ""))
    raw = _URL.sub("", _TAGS.sub("", raw))
    out = " ".join(raw.split())[:limit]
    if required and not out:
        raise DashboardError(f"Falta '{name}'.")
    return out


def build_dashboard(spec: dict[str, Any], saved: dict[str, SavedQueryRef], *, preset: bool = False) -> Dashboard:
    """Valida la especificación del LLM contra las consultas realmente guardadas."""
    raw_panels = spec.get("panels")
    if not isinstance(raw_panels, list) or not raw_panels:
        raise DashboardError("El tablero necesita al menos un panel.")
    if len(raw_panels) > MAX_PANELS:
        raise DashboardError(f"Máximo {MAX_PANELS} paneles.")

    panels: list[Panel] = []
    for i, p in enumerate(raw_panels, 1):
        if not isinstance(p, dict):
            raise DashboardError(f"Panel {i}: formato inválido.")
        qid = str(p.get("query_id", ""))
        ref = saved.get(qid)
        if ref is None:
            raise DashboardError(
                f"Panel {i}: query_id '{qid[:40]}' no se guardó en esta conversación. Usa un query_id que devolvió save_query."
            )
        chart = str(p.get("chart", "")).lower()
        if chart not in CHART_TYPES:
            raise DashboardError(f"Panel {i}: chart debe ser uno de {', '.join(CHART_TYPES)}.")
        x = p.get("x") or None
        y = p.get("y") or None
        series = p.get("series") or None
        for label, col in (("x", x), ("y", y), ("series", series)):
            if col is not None and ref.column_type(str(col)) is None:
                names = ", ".join(n for n, _ in ref.columns)
                raise DashboardError(f"Panel {i}: la columna {label}='{col}' no existe. Columnas: {names}.")
        if chart != "table":
            if y is None:
                raise DashboardError(f"Panel {i}: '{chart}' necesita la columna numérica y.")
            if (ref.column_type(str(y)) or "").lower() not in NUMERIC_TYPES:
                raise DashboardError(f"Panel {i}: y='{y}' no es numérica.")
            if chart in CATEGORY_CHARTS and x is None:
                raise DashboardError(f"Panel {i}: '{chart}' necesita la columna x (categoría o fecha).")
        if series and (ref.column_type(str(series)) or "").lower() in NUMERIC_TYPES:
            raise DashboardError(f"Panel {i}: series='{series}' es numérica; series debe ser una categoría (texto) con pocos valores.")
        if chart in ("hbar", "donut") and series:
            raise DashboardError(f"Panel {i}: '{chart}' no admite series; usa bar o stacked para comparar grupos.")
        if chart == "donut" and series:
            raise DashboardError(f"Panel {i}: la torta no admite series; usa barras.")
        if chart == "stacked" and not series:
            raise DashboardError(f"Panel {i}: 'stacked' necesita la columna series (qué se apila).")
        if chart == "scatter":
            if x is None or (ref.column_type(str(x)) or "").lower() not in NUMERIC_TYPES:
                raise DashboardError(f"Panel {i}: la dispersión necesita x numérica (dos medidas, una por eje).")
        panels.append(Panel(
            query_id=qid,
            title=_text(p.get("title") or ref.title, 120, required=True, name="title"),
            chart=chart,
            x=str(x) if x else None,
            y=str(y) if y else None,
            series=str(series) if series else None,
            unit=_text(p.get("unit"), 40),
            columns=tuple({"name": n, "type": t} for n, t in ref.columns),
            total_rows=ref.total_rows,
        ))

    return Dashboard(
        title=_text(spec.get("title"), 120, required=True, name="title"),
        summary=_text(spec.get("summary"), 400),
        source=_text(spec.get("source"), 160, required=True, name="source"),
        period=_text(spec.get("period"), 60, required=True, name="period"),
        coverage=_text(spec.get("coverage"), 60) or "Nacional",
        panels=tuple(panels),
        preset=preset,
        notes=tuple(_text(n, 200) for n in (spec.get("notes") or [])[:3] if n),
    )


def auto_dashboard(question: str, saved: dict[str, SavedQueryRef]) -> Dashboard | None:
    """Respaldo si el modelo guardó consultas pero no llegó a llamar a render_dashboard."""
    panels = []
    for ref in list(saved.values())[:MAX_PANELS]:
        time_col = next((n for n, _ in ref.columns if n.lower() in TIME_NAMES), None)
        text_col = time_col or next((n for n, t in ref.columns if t.lower() not in NUMERIC_TYPES), None)
        num_col = next((n for n, t in ref.columns if t.lower() in NUMERIC_TYPES and n != text_col), None)
        chart = "bar" if text_col and num_col else "table"
        panels.append({"query_id": ref.query_id, "title": ref.title, "chart": chart,
                       "x": text_col if chart != "table" else None, "y": num_col if chart != "table" else None})
    if not panels:
        return None
    return build_dashboard({
        "title": question[:120] or "Consulta",
        "summary": "",
        "source": "Datos abiertos de Guatemala", "period": "ver tabla", "panels": panels,
    }, saved)
