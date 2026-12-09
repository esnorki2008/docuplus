-- Ubicación de las gasolineras del catálogo del MEM (dato interno: no se publica ni lo lee el
-- rol `miguate_reader`). Coordenadas de bases abiertas de lugares (OpenStreetMap, ODbL; Overture
-- Maps, CDLA-Permissive-2.0; Foursquare Open Source Places, Apache-2.0), del seed de ubicaciones
-- (puede traer puntos de Google Maps, marcados como `google_maps`: no se publican en otro mapa) o
-- de revisión manual. Migración aditiva: el código anterior no la usa, así que el rollback es
-- seguro.

-- Copia de las gasolineras de cada fuente (`ingest osm-fuel`, `ingest fuel-pois`), con el
-- departamento y municipio que las contienen. Cada ingesta reemplaza solo las de su fuente.
CREATE TABLE IF NOT EXISTS fuel_pois (
    source TEXT NOT NULL CHECK (source IN ('osm', 'overture', 'foursquare')),
    source_id TEXT NOT NULL CHECK (length(source_id) BETWEEN 1 AND 64),
    name TEXT,
    brand TEXT,
    operator TEXT,
    lat DOUBLE PRECISION NOT NULL CHECK (lat BETWEEN 13.5 AND 18.0),
    lng DOUBLE PRECISION NOT NULL CHECK (lng BETWEEN -92.5 AND -88.0),
    departamento TEXT,
    municipio TEXT,
    tags JSONB NOT NULL DEFAULT '{}'::jsonb,
    fetched_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (source, source_id)
);

-- Una fila por licencia ubicada; una licencia sin fila está pendiente de ubicar.
-- `auto`: empate automático con una base abierta (la siguiente ingesta lo puede recalcular).
-- `verified`: revisada por una persona. `rejected`: revisada y no se pudo ubicar.
CREATE TABLE IF NOT EXISTS station_locations (
    licencia TEXT PRIMARY KEY REFERENCES stations (licencia),
    lat DOUBLE PRECISION CHECK (lat BETWEEN 13.5 AND 18.0),
    lng DOUBLE PRECISION CHECK (lng BETWEEN -92.5 AND -88.0),
    source TEXT NOT NULL CHECK (
        source IN ('osm', 'overture', 'foursquare', 'google_maps', 'geocodificada', 'manual')
    ),
    poi_source TEXT CHECK (poi_source IN ('osm', 'overture', 'foursquare')),
    poi_id TEXT,
    match_method TEXT NOT NULL,
    match_score DOUBLE PRECISION,
    status TEXT NOT NULL CHECK (status IN ('auto', 'verified', 'rejected')),
    -- punto: la gasolinera misma; direccion: una calle; aproximada: aldea, kilómetro o dudosa.
    precision TEXT CHECK (precision IN ('punto', 'direccion', 'aproximada')),
    -- Por qué desconfiar de la coordenada (vacío si no hay motivo).
    advertencia TEXT NOT NULL DEFAULT '',
    notes TEXT NOT NULL DEFAULT '',
    updated_at TIMESTAMPTZ NOT NULL,
    CHECK ((lat IS NULL) = (lng IS NULL)),
    CHECK (status = 'rejected' OR lat IS NOT NULL),
    CHECK ((poi_source IS NULL) = (poi_id IS NULL))
);
