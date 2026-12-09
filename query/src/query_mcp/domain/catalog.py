"""Catálogo curado: la lista blanca de tablas y vistas que ve el agente, y cómo se unen.

Una tabla que no está aquí no se describe. `contact_messages` queda fuera a propósito (datos
personales) y el rol de base de datos tampoco puede leerla, así que no sale por ninguna consulta.
"""

from __future__ import annotations

from .entities import Relationship, TableDescriptor, TableKind

_MEM = "DGH-MEM: precios de combustibles"
_INE_VITALES = "INE: Estadísticas Vitales"
_DEPT = ("year", "codigo_departamento", "departamento")

CATALOG: tuple[TableDescriptor, ...] = (
    # ---------------------------------------------------------------- vistas planas (preferidas)
    TableDescriptor("query_views.population_department", "poblacion", TableKind.VIEW,
                    "Población proyectada por departamento y año (suma de municipios). Denominador para tasas por habitante.",
                    "INE: proyecciones de población", _DEPT),
    TableDescriptor("query_views.station_prices", "combustibles", TableKind.VIEW,
                    "Precio por gasolinera y día con su nombre, departamento y municipio. servicio: A autoservicio, C completo; combustible: regular, superior, diesel.",
                    _MEM, ("date", "licencia", "departamento", "municipio")),
    TableDescriptor("query_views.vehicle_monthly", "vehiculos", TableKind.VIEW,
                    "Altas de vehículos por año, mes y categoría (moto, auto, pickup, camioneta, pesado).",
                    "SAT: parque vehicular", ("year", "month")),
    TableDescriptor("query_views.vehicle_departments", "vehiculos", TableKind.VIEW,
                    "Altas de vehículos por año, departamento y categoría.", "SAT: parque vehicular", ("year", "departamento")),
    TableDescriptor("query_views.vehicle_municipalities", "vehiculos", TableKind.VIEW,
                    "Altas de vehículos por año, departamento, municipio y categoría.", "SAT: parque vehicular",
                    ("year", "departamento", "municipio")),
    TableDescriptor("query_views.vehicle_brands", "vehiculos", TableKind.VIEW,
                    "Altas por año, categoría y marca.", "SAT: parque vehicular", ("year",)),
    TableDescriptor("query_views.vehicle_electric", "vehiculos", TableKind.VIEW,
                    "Altas de eléctricos e híbridos por año, grupo (moto/carro), tren motriz, marca y línea.",
                    "SAT: parque vehicular", ("year",)),
    TableDescriptor("query_views.vehicle_lines", "vehiculos", TableKind.VIEW,
                    "Altas por año, categoría, marca y línea (modelo); solo las líneas más registradas de cada año.",
                    "SAT: parque vehicular", ("year", "brand")),
    TableDescriptor("query_views.births_year", "nacimientos", TableKind.VIEW,
                    "Nacimientos nacionales por año: total, niños, niñas, cesáreas y población.", _INE_VITALES, ("year",)),
    TableDescriptor("query_views.births_department", "nacimientos", TableKind.VIEW,
                    "Nacimientos por año y departamento (ocurrencia), con cesáreas, partos con comadrona y en casa.",
                    _INE_VITALES, _DEPT),
    TableDescriptor("query_views.births_municipality", "nacimientos", TableKind.VIEW,
                    "Nacimientos por año y municipio: por ocurrencia (births) y por residencia de la madre.",
                    _INE_VITALES, ("year", "codigo_municipio", "departamento", "municipio")),
    TableDescriptor("query_views.deaths_year", "defunciones", TableKind.VIEW,
                    "Defunciones nacionales por año y sexo.", _INE_VITALES, ("year",)),
    TableDescriptor("query_views.deaths_department", "defunciones", TableKind.VIEW,
                    "Defunciones por año y departamento.", _INE_VITALES, _DEPT),
    TableDescriptor("query_views.deaths_municipality", "defunciones", TableKind.VIEW,
                    "Defunciones por año y municipio (solo código: une con population_municipal.codigo para el nombre).",
                    _INE_VITALES, ("year", "codigo_municipio")),
    TableDescriptor("query_views.construction_national", "construcciones", TableKind.VIEW,
                    "Construcción privada nacional por año: licencias, área (m²) y costo (GTQ).", "INE: construcción privada", ("year",)),
    TableDescriptor("query_views.construction_department", "construcciones", TableKind.VIEW,
                    "Construcción privada por año y departamento: licencias, área (m²) y costo (GTQ).",
                    "INE: construcción privada", _DEPT),
    TableDescriptor("query_views.hospital_department", "hospitales", TableKind.VIEW,
                    "Hospitales privados por año y departamento: consultas externas y egresos (internos). NULL = sin dato.",
                    "INE: estadísticas hospitalarias", _DEPT),
    TableDescriptor("query_views.accidents_year", "accidentes", TableKind.VIEW,
                    "Accidentes de tránsito nacionales por año: hechos, vehículos, víctimas, heridos y fallecidos.",
                    "INE / PNC: hechos de tránsito", ("year",)),
    TableDescriptor("query_views.accidents_department", "accidentes", TableKind.VIEW,
                    "Accidentes por departamento del último año publicado: hechos, fallecidos, heridos, vehículos y motos.",
                    "INE / PNC: hechos de tránsito", ("year", "departamento")),
    TableDescriptor("query_views.accident_brands", "accidentes", TableKind.VIEW,
                    "Vehículos involucrados en hechos de tránsito por año, departamento, tipo de vehículo y marca. brand = 'IGNORADO' es sin marca.",
                    "PNC: hechos de tránsito", ("year", "departamento", "brand")),
    # ---------------------------------------------------------------- tablas de miguate
    TableDescriptor("public.capital_prices", "combustibles", TableKind.RELATIONAL,
                    "Precio promedio diario en Ciudad Capital (Q/galón) de regular, superior y diésel, con el tipo de cambio del día.",
                    _MEM, ("date",)),
    TableDescriptor("public.stations", "combustibles", TableKind.RELATIONAL,
                    "Catálogo de gasolineras: licencia, nombre, departamento y municipio.", _MEM,
                    ("licencia", "departamento", "municipio")),
    TableDescriptor("public.station_reports", "combustibles", TableKind.RELATIONAL,
                    "Precio reportado por gasolinera, día, servicio y combustible (sin nombres: ver query_views.station_prices).",
                    _MEM, ("date", "licencia")),
    TableDescriptor("public.exchange_rates", "tipo-de-cambio", TableKind.RELATIONAL,
                    "Tipo de cambio de referencia del Banguat (quetzales por dólar), un valor por día.", "Banco de Guatemala", ("date",)),
    TableDescriptor("public.population_municipal", "poblacion", TableKind.RELATIONAL,
                    "Proyección de población por municipio y año. `codigo` es el código DDMM del INE.",
                    "INE: proyecciones de población", ("year", "codigo", "departamento", "municipio")),
    TableDescriptor("public.fuel_pois", "ubicaciones", TableKind.RELATIONAL,
                    "Gasolineras de bases abiertas (OSM, Overture, Foursquare) con coordenadas, departamento y municipio.",
                    "OpenStreetMap / Overture / Foursquare", ("departamento", "municipio")),
    TableDescriptor("public.station_locations", "ubicaciones", TableKind.RELATIONAL,
                    "Coordenadas de cada licencia, con fuente, estado (auto, verified, rejected), precisión y advertencias.",
                    "interno", ("licencia",)),
    TableDescriptor("public.vehicle_tables", "vehiculos", TableKind.CONDENSED,
                    "Parque vehicular condensado (tuplas JSON). Prefiere las vistas query_views.vehicle_*.", "SAT: parque vehicular"),
    TableDescriptor("public.accident_tables", "accidentes", TableKind.CONDENSED,
                    "Accidentes condensados (JSON). Prefiere query_views.accidents_*.", "INE / PNC: hechos de tránsito"),
    TableDescriptor("public.birth_tables", "nacimientos", TableKind.CONDENSED,
                    "Nacimientos condensados (JSON). Prefiere query_views.births_*.", _INE_VITALES),
    TableDescriptor("public.death_tables", "defunciones", TableKind.CONDENSED,
                    "Defunciones condensadas (JSON). Prefiere query_views.deaths_*.", _INE_VITALES),
    TableDescriptor("public.construction_tables", "construcciones", TableKind.CONDENSED,
                    "Construcción condensada (JSON). Prefiere query_views.construction_*.", "INE: construcción privada"),
    TableDescriptor("public.hospital_tables", "hospitales", TableKind.CONDENSED,
                    "Hospitales condensados (JSON). Prefiere query_views.hospital_department.", "INE: estadísticas hospitalarias"),
    TableDescriptor("public.source_meta", "metadatos", TableKind.META,
                    "Fuente, URL y fecha de actualización de cada dataset (clave `dataset`). Úsala para citar la fuente.", "interno",
                    ("dataset",)),
    TableDescriptor("public.station_rejected", "combustibles", TableKind.META,
                    "Reportes descartados en la ingesta y el motivo.", _MEM),
    TableDescriptor("public.ingest_runs", "metadatos", TableKind.META,
                    "Auditoría de corridas de ingesta, semilla y reconstrucción.", "interno"),
    TableDescriptor("public.location_searches", "ubicaciones", TableKind.META,
                    "Búsquedas hechas para ubicar gasolineras.", "interno", ("licencia",)),
    TableDescriptor("public.location_candidates", "ubicaciones", TableKind.META,
                    "Lugares devueltos por cada búsqueda (search_id), en orden.", "interno"),
    TableDescriptor("public.station_locations_revision", "ubicaciones", TableKind.META,
                    "Vista: ubicaciones automáticas no exactas o con advertencia.", "interno", ("licencia",)),
)

RELATIONSHIPS: tuple[Relationship, ...] = (
    Relationship("query_views.births_department", "query_views.population_department",
                 "year AND codigo_departamento", "Tasa de natalidad: births * 1000.0 / population."),
    Relationship("query_views.deaths_department", "query_views.population_department",
                 "year AND codigo_departamento", "Tasa de mortalidad por 1,000 habitantes."),
    Relationship("query_views.births_department", "query_views.deaths_department",
                 "year AND codigo_departamento", "Crecimiento natural: births - deaths."),
    Relationship("query_views.construction_department", "query_views.population_department",
                 "year AND codigo_departamento", "Licencias o m² construidos por habitante."),
    Relationship("query_views.hospital_department", "query_views.population_department",
                 "year AND codigo_departamento", "Consultas privadas por habitante."),
    Relationship("query_views.vehicle_departments", "query_views.population_department",
                 "year AND departamento", "Altas de vehículos por habitante."),
    Relationship("query_views.accidents_department", "query_views.vehicle_departments",
                 "year AND departamento", "Accidentes frente a altas de motos o autos."),
    Relationship("query_views.accident_brands", "query_views.vehicle_brands",
                 "year AND brand (vehicle_type 'Motocicleta' con category 'moto')",
                 "Motos accidentadas por cada mil altas de la misma marca."),
    Relationship("query_views.births_municipality", "public.population_municipal",
                 "births_municipality.year = population_municipal.year AND codigo_municipio = population_municipal.codigo",
                 "Natalidad municipal."),
    Relationship("query_views.deaths_municipality", "public.population_municipal",
                 "deaths_municipality.year = population_municipal.year AND codigo_municipio = population_municipal.codigo",
                 "Nombre del municipio y tasa de mortalidad municipal."),
    Relationship("query_views.station_prices", "public.capital_prices", "date",
                 "Precio de cada gasolinera contra el promedio de la capital ese día."),
    Relationship("public.capital_prices", "public.exchange_rates", "date", "Precios en dólares: precio / rate."),
    Relationship("public.stations", "public.station_locations", "licencia", "Coordenadas de cada gasolinera."),
    Relationship("query_views.station_prices", "query_views.population_department",
                 "departamento (y el year de la fecha: extract(year FROM date))", "Precio promedio por departamento junto a su población."),
)

CONVENTIONS = (
    "departamento y municipio van en MAYÚSCULAS sin tildes (p. ej. 'SACATEPEQUEZ'); compara con upper().",
    "codigo_departamento es '01'..'22'; codigo_municipio es 'DDMM' y left(codigo_municipio, 2) es su departamento.",
    "Las vistas viven en el esquema query_views; está en el search_path, pero escribe el nombre calificado.",
    "Pon alias únicos a las columnas de un JOIN (no dos columnas 'departamento'): el frontend usa los nombres como encabezados.",
    "Agrega ORDER BY explícito: así el backend pagina en el orden que esperas.",
    "Para tasas usa decimales: births * 1000.0 / population, y round(x::numeric, 2).",
)

EXAMPLES = (
    {
        "goal": "Natalidad y mortalidad por departamento en 2024",
        "sql": (
            "SELECT p.departamento, p.population, b.births, d.deaths,\n"
            "       round(b.births * 1000.0 / p.population, 2) AS birth_rate_per_1000,\n"
            "       round(d.deaths * 1000.0 / p.population, 2) AS death_rate_per_1000\n"
            "FROM query_views.population_department p\n"
            "JOIN query_views.births_department b USING (year, codigo_departamento)\n"
            "JOIN query_views.deaths_department d USING (year, codigo_departamento)\n"
            "WHERE p.year = 2024\n"
            "ORDER BY birth_rate_per_1000 DESC"
        ),
    },
    {
        "goal": "Precio promedio por departamento contra el promedio de la capital",
        "sql": (
            "SELECT sp.departamento, sp.combustible,\n"
            "       round(avg(sp.precio)::numeric, 2) AS avg_station_price,\n"
            "       round(avg(CASE sp.combustible WHEN 'regular' THEN cp.regular\n"
            "                 WHEN 'superior' THEN cp.superior ELSE cp.diesel END)::numeric, 2) AS avg_capital_price\n"
            "FROM query_views.station_prices sp\n"
            "JOIN public.capital_prices cp USING (date)\n"
            "WHERE sp.servicio = 'A'\n"
            "GROUP BY sp.departamento, sp.combustible\n"
            "ORDER BY sp.departamento, sp.combustible"
        ),
    },
)


def _normalize(table: str) -> str:
    return table.strip().strip('"').lower()


_BY_TABLE = {d.table: d for d in CATALOG}


def find_table(table: str) -> TableDescriptor | None:
    """Acepta el nombre calificado o solo el nombre (busca primero en query_views, luego en public)."""
    key = _normalize(table)
    if key in _BY_TABLE:
        return _BY_TABLE[key]
    return _BY_TABLE.get(f"query_views.{key}") or _BY_TABLE.get(f"public.{key}")


def table_names() -> list[str]:
    return [d.table for d in CATALOG]


def relationships_for(table: str | None) -> list[Relationship]:
    if table is None:
        return list(RELATIONSHIPS)
    descriptor = find_table(table)
    if descriptor is None:
        return []
    return [r for r in RELATIONSHIPS if descriptor.table in (r.left, r.right)]
