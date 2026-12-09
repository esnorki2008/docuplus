-- Vistas planas para el servidor MCP `query` (no forman parte de miguate: son solo de lectura).
-- Convierten las tablas condensadas JSONB en filas y columnas, para que el agente LLM pueda unir
-- datasets con SQL normal. Llaves de unión comunes:
--   year (int), date (date), departamento (texto en MAYÚSCULAS sin tildes),
--   codigo_departamento ('01'..'22'), codigo_municipio ('DDMM', igual a population_municipal.codigo).

CREATE SCHEMA IF NOT EXISTS query_views;

-- ------------------------------------------------------------------ población
CREATE OR REPLACE VIEW query_views.population_department AS
SELECT left(codigo, 2) AS codigo_departamento,
       departamento,
       year,
       sum(total)::bigint AS population
FROM public.population_municipal
GROUP BY left(codigo, 2), departamento, year;

-- ------------------------------------------------------------------ combustibles
CREATE OR REPLACE VIEW query_views.station_prices AS
SELECT r.date,
       r.licencia,
       s.nombre,
       s.departamento,
       s.municipio,
       r.servicio,
       r.combustible,
       r.precio
FROM public.station_reports r
JOIN public.stations s USING (licencia);

-- ------------------------------------------------------------------ vehículos (tuplas JSON)
CREATE OR REPLACE VIEW query_views.vehicle_monthly AS
SELECT (e ->> 0)::int AS year, (e ->> 1)::int AS month, e ->> 2 AS category, (e ->> 3)::bigint AS registrations
FROM public.vehicle_tables t, jsonb_array_elements(t.data) e
WHERE t.name = 'monthly';

CREATE OR REPLACE VIEW query_views.vehicle_departments AS
SELECT (e ->> 0)::int AS year, e ->> 1 AS departamento, e ->> 2 AS category, (e ->> 3)::bigint AS registrations
FROM public.vehicle_tables t, jsonb_array_elements(t.data) e
WHERE t.name = 'departments';

CREATE OR REPLACE VIEW query_views.vehicle_municipalities AS
SELECT (e ->> 0)::int AS year, e ->> 1 AS departamento, e ->> 2 AS municipio, e ->> 3 AS category,
       (e ->> 4)::bigint AS registrations
FROM public.vehicle_tables t, jsonb_array_elements(t.data) e
WHERE t.name = 'municipalities';

CREATE OR REPLACE VIEW query_views.vehicle_brands AS
SELECT (e ->> 0)::int AS year, e ->> 1 AS category, e ->> 2 AS brand, (e ->> 3)::bigint AS registrations
FROM public.vehicle_tables t, jsonb_array_elements(t.data) e
WHERE t.name = 'brands';

CREATE OR REPLACE VIEW query_views.vehicle_electric AS
SELECT (e ->> 0)::int AS year, e ->> 1 AS vehicle_group, e ->> 2 AS powertrain, e ->> 3 AS brand,
       e ->> 4 AS line, (e ->> 5)::bigint AS registrations
FROM public.vehicle_tables t, jsonb_array_elements(t.data) e
WHERE t.name = 'electric';

-- Altas por línea (modelo): solo las líneas más registradas de cada año que guarda la ingesta.
CREATE OR REPLACE VIEW query_views.vehicle_lines AS
SELECT (e ->> 0)::int AS year, e ->> 1 AS category, e ->> 2 AS brand, e ->> 3 AS line,
       (e ->> 4)::bigint AS registrations
FROM public.vehicle_tables t, jsonb_array_elements(t.data) e
WHERE t.name = 'lines';

-- ------------------------------------------------------------------ nacimientos
-- Los arreglos por departamento/municipio se alinean con data->'years' (posición i).
CREATE OR REPLACE VIEW query_views.births_year AS
SELECT (y ->> 'year')::int AS year,
       (y ->> 'births')::bigint AS births,
       (y ->> 'boys')::bigint AS boys,
       (y ->> 'girls')::bigint AS girls,
       (y -> 'delivery' ->> 'cesarean')::bigint AS cesarean,
       (y ->> 'population')::bigint AS population
FROM public.birth_tables t, jsonb_array_elements(t.data -> 'years') y
WHERE t.name = 'nacimientos';

CREATE OR REPLACE VIEW query_views.births_department AS
SELECT (y.v ->> 'year')::int AS year,
       d ->> 'code' AS codigo_departamento,
       d ->> 'name' AS departamento,
       (d -> 'births' ->> (y.i - 1)::int)::bigint AS births,
       (d -> 'cesarean' ->> (y.i - 1)::int)::bigint AS cesarean,
       (d -> 'midwife' ->> (y.i - 1)::int)::bigint AS midwife,
       (d -> 'home' ->> (y.i - 1)::int)::bigint AS home_births
FROM public.birth_tables t,
     jsonb_array_elements(t.data -> 'years') WITH ORDINALITY y (v, i),
     jsonb_array_elements(t.data -> 'departments') d
WHERE t.name = 'nacimientos';

CREATE OR REPLACE VIEW query_views.births_municipality AS
SELECT (y.v ->> 'year')::int AS year,
       m ->> 'code' AS codigo_municipio,
       m ->> 'department' AS departamento,
       m ->> 'name' AS municipio,
       (m -> 'births' ->> (y.i - 1)::int)::bigint AS births,
       (m -> 'residence' ->> (y.i - 1)::int)::bigint AS births_by_residence
FROM public.birth_tables t,
     jsonb_array_elements(t.data -> 'years') WITH ORDINALITY y (v, i),
     jsonb_array_elements(t.data -> 'municipalities') m
WHERE t.name = 'nacimientos';

-- ------------------------------------------------------------------ defunciones
CREATE OR REPLACE VIEW query_views.deaths_year AS
SELECT (y ->> 'year')::int AS year,
       (y ->> 'deaths')::bigint AS deaths,
       (y ->> 'men')::bigint AS men,
       (y ->> 'women')::bigint AS women
FROM public.death_tables t, jsonb_array_elements(t.data -> 'years') y
WHERE t.name = 'defunciones';

CREATE OR REPLACE VIEW query_views.deaths_department AS
SELECT (y.v ->> 'year')::int AS year,
       d ->> 'code' AS codigo_departamento,
       d ->> 'name' AS departamento,
       (d -> 'deaths' ->> (y.i - 1)::int)::bigint AS deaths
FROM public.death_tables t,
     jsonb_array_elements(t.data -> 'years') WITH ORDINALITY y (v, i),
     jsonb_array_elements(t.data -> 'departments') d
WHERE t.name = 'defunciones';

CREATE OR REPLACE VIEW query_views.deaths_municipality AS
SELECT (y.v ->> 'year')::int AS year,
       m ->> 'code' AS codigo_municipio,
       (m -> 'deaths' ->> (y.i - 1)::int)::bigint AS deaths
FROM public.death_tables t,
     jsonb_array_elements(t.data -> 'years') WITH ORDINALITY y (v, i),
     jsonb_array_elements(t.data -> 'municipalities') m
WHERE t.name = 'defunciones';

-- ------------------------------------------------------------------ construcciones
CREATE OR REPLACE VIEW query_views.construction_national AS
SELECT (n ->> 'year')::int AS year,
       (n ->> 'count')::bigint AS permits,
       (n ->> 'areaM2')::double precision AS area_m2,
       (n ->> 'costGtq')::double precision AS cost_gtq
FROM public.construction_tables t, jsonb_array_elements(t.data -> 'national') n
WHERE t.name = 'construcciones';

CREATE OR REPLACE VIEW query_views.construction_department AS
SELECT (y.v #>> '{}')::int AS year,
       d ->> 'code' AS codigo_departamento,
       d ->> 'name' AS departamento,
       (d -> 'series' -> (y.i - 1)::int ->> 'count')::bigint AS permits,
       (d -> 'series' -> (y.i - 1)::int ->> 'areaM2')::double precision AS area_m2,
       (d -> 'series' -> (y.i - 1)::int ->> 'costGtq')::double precision AS cost_gtq
FROM public.construction_tables t,
     jsonb_array_elements(t.data -> 'years') WITH ORDINALITY y (v, i),
     jsonb_array_elements(t.data -> 'departments') d
WHERE t.name = 'construcciones';

-- ------------------------------------------------------------------ hospitales privados
CREATE OR REPLACE VIEW query_views.hospital_department AS
SELECT (y.v #>> '{}')::int AS year,
       d ->> 'code' AS codigo_departamento,
       d ->> 'name' AS departamento,
       (d -> 'external' ->> (y.i - 1)::int)::bigint AS outpatient_visits,
       (d -> 'internal' ->> (y.i - 1)::int)::bigint AS inpatient_discharges
FROM public.hospital_tables t,
     jsonb_array_elements(t.data -> 'years') WITH ORDINALITY y (v, i),
     jsonb_array_elements(t.data -> 'departments') d
WHERE t.name = 'hospitales';

-- ------------------------------------------------------------------ accidentes
CREATE OR REPLACE VIEW query_views.accidents_year AS
SELECT (s ->> 'year')::int AS year,
       (s ->> 'accidents')::bigint AS accidents,
       (s ->> 'vehicles')::bigint AS vehicles,
       (s ->> 'victims')::bigint AS victims,
       (s ->> 'injured')::bigint AS injured,
       (s ->> 'deaths')::bigint AS deaths
FROM public.accident_tables t, jsonb_array_elements(t.data -> 'series') s
WHERE t.name = 'accidentes';

CREATE OR REPLACE VIEW query_views.accidents_department AS
SELECT (t.data ->> 'year')::int AS year,
       d ->> 'department' AS departamento,
       (d ->> 'accidents')::bigint AS accidents,
       (d ->> 'deaths')::bigint AS deaths,
       (d ->> 'injured')::bigint AS injured,
       (d ->> 'vehicles')::bigint AS vehicles,
       (d ->> 'motos')::bigint AS motorcycles
FROM public.accident_tables t, jsonb_array_elements(t.data -> 'departments') d
WHERE t.name = 'accidentes';

-- Vehículos involucrados en hechos de tránsito por marca y tipo (PNC). Marca en mayúsculas.
CREATE OR REPLACE VIEW query_views.accident_brands AS
SELECT (b ->> 'year')::int AS year, b ->> 'department' AS departamento, b ->> 'vehicle' AS vehicle_type,
       upper(b ->> 'brand') AS brand, (b ->> 'count')::bigint AS vehicles_involved
FROM public.accident_tables t, jsonb_array_elements(t.data -> 'brands') b
WHERE t.name = 'marcas';
