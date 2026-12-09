"""Tableros precargados: demo de respaldo si el agente LLM falla o no hay llave.

No pasan por el modelo: el backend guarda SQL fijo con `save_query` (misma validación del MCP)
y arma el tablero. Los query_id se reutilizan unas horas para no llenar `saved_queries`.
"""
from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any

from adi.domain.dashboard import SavedQueryRef, build_dashboard

from .ports import ToolServer


@dataclass(frozen=True)
class PresetQuery:
    key: str
    title: str
    sql: str


@dataclass(frozen=True)
class Preset:
    id: str
    title: str
    description: str
    source: str
    period: str
    coverage: str
    queries: tuple[PresetQuery, ...]
    panels: tuple[dict[str, Any], ...]  # usan "query": key en lugar de query_id
    notes: tuple[str, ...] = ()


PRESETS: tuple[Preset, ...] = (
    Preset(
        id="vitales", title="Nacimientos y defunciones por departamento",
        description="Natalidad y mortalidad 2024 con población de referencia.",
        source="INE: Estadísticas Vitales (demo)", period="2024", coverage="Departamental",
        queries=(
            PresetQuery("dep", "Nacimientos y defunciones por departamento, 2024", """
SELECT p.departamento, b.births AS nacimientos, d.deaths AS defunciones, p.population AS poblacion
FROM query_views.population_department p
JOIN query_views.births_department b USING (year, codigo_departamento)
JOIN query_views.deaths_department d USING (year, codigo_departamento)
WHERE p.year = 2024 ORDER BY nacimientos DESC LIMIT 50"""),
            PresetQuery("nac", "Nacimientos nacionales por año", """
SELECT year AS anio, births AS nacimientos, cesarean AS cesareas FROM query_views.births_year ORDER BY anio LIMIT 50"""),
        ),
        panels=(
            {"query": "nac", "title": "Nacimientos 2024", "chart": "kpi", "x": "anio", "y": "nacimientos", "unit": "nacimientos"},
            {"query": "dep", "title": "Nacimientos por departamento", "chart": "bar", "x": "departamento", "y": "nacimientos", "unit": "nacimientos"},
            {"query": "dep", "title": "Defunciones por departamento", "chart": "donut", "x": "departamento", "y": "defunciones", "unit": "defunciones"},
            {"query": "dep", "title": "Detalle", "chart": "table"},
        ),
        notes=("Cifras ficticias de demostración.",),
    ),
    Preset(
        id="combustibles", title="Precios de combustibles",
        description="Precio promedio diario por tipo de combustible.",
        source="DGH-MEM (demo)", period="2-6 nov 2026", coverage="Nacional",
        queries=(
            PresetQuery("dia", "Precio promedio por día y combustible", """
SELECT date AS fecha, combustible, round(avg(precio)::numeric, 2) AS precio_promedio
FROM query_views.station_prices GROUP BY date, combustible ORDER BY fecha, combustible"""),
            PresetQuery("dep", "Precio promedio de la regular por departamento", """
SELECT departamento, round(avg(precio)::numeric, 2) AS precio_regular
FROM query_views.station_prices WHERE combustible = 'regular'
GROUP BY departamento ORDER BY precio_regular DESC"""),
        ),
        panels=(
            {"query": "dia", "title": "Precio promedio por día", "chart": "line", "x": "fecha", "y": "precio_promedio", "series": "combustible", "unit": "GTQ/galón"},
            {"query": "dep", "title": "Gasolina regular por departamento", "chart": "bar", "x": "departamento", "y": "precio_regular", "unit": "GTQ/galón"},
        ),
    ),
    Preset(
        id="vehiculos", title="Parque vehicular",
        description="Altas de vehículos por categoría y mes.",
        source="SAT (demo)", period="2024-2025", coverage="Nacional",
        queries=(
            PresetQuery("cat", "Altas por categoría, 2025", """
SELECT category AS categoria, sum(registrations) AS altas FROM query_views.vehicle_monthly
WHERE year = 2025 GROUP BY category ORDER BY altas DESC"""),
            PresetQuery("mes", "Altas por año y categoría", """
SELECT year::text AS anio, category AS categoria, sum(registrations) AS altas FROM query_views.vehicle_monthly
GROUP BY year, category ORDER BY anio, categoria"""),
        ),
        panels=(
            {"query": "cat", "title": "Altas 2025 por categoría", "chart": "donut", "x": "categoria", "y": "altas", "unit": "vehículos"},
            {"query": "mes", "title": "Comparación 2024 vs 2025", "chart": "bar", "x": "categoria", "y": "altas", "series": "anio", "unit": "vehículos"},
        ),
    ),
    Preset(
        id="cambio", title="Tipo de cambio",
        description="Quetzales por dólar, últimos días.",
        source="Banguat (demo)", period="2-6 nov 2026", coverage="Nacional",
        queries=(
            PresetQuery("fx", "Tipo de cambio diario", """
SELECT date AS fecha, rate AS quetzales_por_dolar FROM public.exchange_rates
WHERE date >= (SELECT max(date) FROM public.exchange_rates) - 60 ORDER BY fecha LIMIT 60"""),
        ),
        panels=(
            {"query": "fx", "title": "Último tipo de cambio", "chart": "kpi", "x": "fecha", "y": "quetzales_por_dolar", "unit": "GTQ por USD"},
            {"query": "fx", "title": "Evolución diaria", "chart": "line", "x": "fecha", "y": "quetzales_por_dolar", "unit": "GTQ por USD"},
        ),
    ),
)

CACHE_TTL_S = 6 * 3600


class PresetDashboardsUseCase:
    def __init__(self, tools: ToolServer) -> None:
        self._tools = tools
        self._cache: dict[str, tuple[float, dict[str, Any]]] = {}

    def list(self) -> list[dict[str, str]]:
        return [{"id": p.id, "title": p.title, "description": p.description, "source": p.source,
                 "period": p.period, "coverage": p.coverage} for p in PRESETS]

    async def build(self, preset_id: str) -> dict[str, Any] | None:
        preset = next((p for p in PRESETS if p.id == preset_id), None)
        if preset is None:
            return None
        hit = self._cache.get(preset_id)
        if hit and time.monotonic() - hit[0] < CACHE_TTL_S:
            return hit[1]
        saved: dict[str, SavedQueryRef] = {}
        ids: dict[str, str] = {}
        async with self._tools.session() as session:
            for q in preset.queries:
                outcome = await session.call("save_query", {"sql": q.sql.strip(), "title": q.title,
                                                            "description": f"Tablero precargado · {preset.source}"})
                if not outcome.ok or not outcome.data:
                    raise RuntimeError(f"save_query falló para {preset.id}/{q.key}: {outcome.error[:200]}")
                ref = SavedQueryRef.from_tool(outcome.data)
                saved[ref.query_id] = ref
                ids[q.key] = ref.query_id
        panels = [{**{k: v for k, v in p.items() if k != "query"}, "query_id": ids[p["query"]]} for p in preset.panels]
        dash = build_dashboard({"title": preset.title, "summary": preset.description, "source": preset.source,
                                "period": preset.period, "coverage": preset.coverage, "panels": panels,
                                "notes": list(preset.notes)}, saved, preset=True).to_dict()
        self._cache[preset_id] = (time.monotonic(), dash)
        return dash
