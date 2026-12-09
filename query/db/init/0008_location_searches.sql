-- Evidencia cruda de cómo se ubicó cada gasolinera (dato interno, como station_locations).
-- Cada búsqueda en Google Maps (u otra fuente) se guarda tal cual, con todos los lugares que
-- devolvió, para volver a revisar las ubicaciones aproximadas o con advertencia, buscarlas de
-- nuevo y corregirlas sin depender de archivos sueltos. Migración aditiva.

-- Una búsqueda: por licencia («ESTACION X Mixco Guatemala»), por municipio («gasolineras en
-- Mixco») o el centro de un municipio («Mixco, Guatemala»).
CREATE TABLE IF NOT EXISTS location_searches (
    id BIGSERIAL PRIMARY KEY,
    source TEXT NOT NULL CHECK (source IN ('google_maps', 'osm', 'overture', 'foursquare', 'manual')),
    kind TEXT NOT NULL CHECK (kind IN ('licencia', 'municipio', 'centro_municipio')),
    licencia TEXT REFERENCES stations (licencia),
    departamento TEXT NOT NULL,
    municipio TEXT NOT NULL,
    query TEXT NOT NULL CHECK (length(query) BETWEEN 1 AND 500),
    -- lugar: la búsqueda abrió un solo lugar; lista: varios; sin_resultados; error (p. ej. la
    -- página se fue a «cómo llegar»).
    result_type TEXT NOT NULL CHECK (result_type IN ('lugar', 'lista', 'sin_resultados', 'error')),
    error TEXT NOT NULL DEFAULT '',
    -- La respuesta tal como se leyó de la fuente.
    raw JSONB NOT NULL DEFAULT '{}'::jsonb,
    searched_on DATE NOT NULL,
    imported_at TIMESTAMPTZ NOT NULL,
    CHECK ((kind = 'licencia') = (licencia IS NOT NULL)),
    UNIQUE NULLS NOT DISTINCT (source, kind, licencia, departamento, municipio, query, searched_on)
);

CREATE INDEX IF NOT EXISTS idx_location_searches_licencia ON location_searches (licencia);
CREATE INDEX IF NOT EXISTS idx_location_searches_municipio
    ON location_searches (departamento, municipio);

-- Cada lugar que devolvió una búsqueda, en su orden, con el departamento y municipio donde cae
-- el punto (límites de Overture; vacío si cae fuera de Guatemala o no se pudo calcular).
CREATE TABLE IF NOT EXISTS location_candidates (
    search_id BIGINT NOT NULL REFERENCES location_searches (id) ON DELETE CASCADE,
    rank SMALLINT NOT NULL CHECK (rank >= 1),
    name TEXT NOT NULL DEFAULT '',
    lat DOUBLE PRECISION CHECK (lat BETWEEN -90 AND 90),
    lng DOUBLE PRECISION CHECK (lng BETWEEN -180 AND 180),
    -- Dirección, categoría o texto de la ficha.
    detail TEXT NOT NULL DEFAULT '',
    departamento TEXT NOT NULL DEFAULT '',
    municipio TEXT NOT NULL DEFAULT '',
    PRIMARY KEY (search_id, rank),
    CHECK ((lat IS NULL) = (lng IS NULL))
);

-- De qué búsqueda y candidato salió el punto guardado (vacío si vino de otra fuente).
ALTER TABLE station_locations
    ADD COLUMN IF NOT EXISTS search_id BIGINT REFERENCES location_searches (id) ON DELETE SET NULL,
    ADD COLUMN IF NOT EXISTS candidate_rank SMALLINT;

-- Cola de trabajo: ubicaciones que no son exactas o traen advertencia, con su evidencia.
CREATE OR REPLACE VIEW station_locations_revision AS
SELECT l.licencia,
       s.nombre,
       s.departamento,
       s.municipio,
       l.lat,
       l.lng,
       l.source,
       l.aproximacion,
       l.advertencia,
       l.search_id,
       l.candidate_rank,
       (SELECT count(*) FROM location_searches q WHERE q.licencia = l.licencia) AS busquedas,
       (SELECT max(q.searched_on) FROM location_searches q WHERE q.licencia = l.licencia)
           AS ultima_busqueda
FROM station_locations l
JOIN stations s USING (licencia)
WHERE l.status = 'auto'
  AND (l.aproximacion IS DISTINCT FROM 'exacta' OR l.advertencia <> '');
