-- Esquema inicial de Gatio Labs (miguate).
-- Regla para rollback seguro: migraciones solo aditivas (expand/contract).

-- Precios promedio diarios en Ciudad Capital (DGH-MEM).
-- Se usa DOUBLE PRECISION a propósito: los derivados deben coincidir bit a bit
-- con el cálculo IEEE-754 float64 de JavaScript.
CREATE TABLE IF NOT EXISTS capital_prices (
    date DATE PRIMARY KEY,
    exchange_rate DOUBLE PRECISION,
    regular DOUBLE PRECISION,
    superior DOUBLE PRECISION,
    diesel DOUBLE PRECISION
);

-- Catálogo de estaciones de servicio (reportes diarios del MEM).
CREATE TABLE IF NOT EXISTS stations (
    licencia TEXT PRIMARY KEY,
    nombre TEXT NOT NULL,
    departamento TEXT NOT NULL,
    municipio TEXT NOT NULL
);

-- Reportes diarios por gasolinera, servicio y combustible.
-- Se usa DOUBLE PRECISION a propósito por paridad IEEE-754 float64 con JS.
CREATE TABLE IF NOT EXISTS station_reports (
    date DATE NOT NULL,
    licencia TEXT NOT NULL REFERENCES stations(licencia),
    servicio TEXT NOT NULL CHECK (servicio IN ('A', 'C')),
    combustible TEXT NOT NULL CHECK (combustible IN ('regular', 'superior', 'diesel')),
    precio DOUBLE PRECISION NOT NULL,
    PRIMARY KEY (date, licencia, servicio, combustible)
);

CREATE INDEX IF NOT EXISTS idx_station_reports_date
    ON station_reports (date);

-- Filas descartadas de reportes por gasolinera (precio cero, negativo o fuera de rango).
CREATE TABLE IF NOT EXISTS station_rejected (
    id BIGSERIAL PRIMARY KEY,
    source_file TEXT NOT NULL,
    row JSONB NOT NULL,
    reason TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_station_rejected_source_file
    ON station_rejected (source_file);

-- Proyecciones de población municipal del INE (ambos sexos).
-- `codigo` conserva el código DDMM del INE para preservar el orden y cruce originales.
CREATE TABLE IF NOT EXISTS population_municipal (
    codigo TEXT NOT NULL DEFAULT '',
    departamento TEXT NOT NULL,
    municipio TEXT NOT NULL,
    year INTEGER NOT NULL,
    total BIGINT NOT NULL,
    PRIMARY KEY (departamento, municipio, year)
);

-- Tablas condensadas del parque vehicular (INE/SAT).
CREATE TABLE IF NOT EXISTS vehicle_tables (
    name TEXT PRIMARY KEY,
    data JSONB NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Tablas de accidentes de tránsito (INE/PNC).
CREATE TABLE IF NOT EXISTS accident_tables (
    name TEXT PRIMARY KEY,
    data JSONB NOT NULL
);

-- Metadatos de origen (reemplaza cada `fuente.json`).
CREATE TABLE IF NOT EXISTS source_meta (
    dataset TEXT PRIMARY KEY,
    meta JSONB NOT NULL
);

-- Derivados listos para servir por HTTP sin re-serializar.
CREATE TABLE IF NOT EXISTS dataset_snapshots (
    name TEXT PRIMARY KEY,
    cutoff DATE NOT NULL,
    body TEXT NOT NULL,
    etag TEXT NOT NULL,
    generated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Auditoría de corridas de ingesta, semilla y reconstrucción.
CREATE TABLE IF NOT EXISTS ingest_runs (
    id BIGSERIAL PRIMARY KEY,
    kind TEXT NOT NULL,
    started_at TIMESTAMPTZ NOT NULL,
    finished_at TIMESTAMPTZ,
    status TEXT NOT NULL,
    summary JSONB NOT NULL DEFAULT '{}'::jsonb
);
