-- Tipo de cambio de referencia del Banguat (quetzales por dólar), un valor por día (`ingest fx`).
-- Completa el dólar de la serie de combustibles desde el 1 oct 2026, cuando termina el archivo de
-- la DGH. Migración aditiva: el código anterior no la usa, así que el rollback del backend sigue
-- siendo seguro. El rol escritor la puede usar por los privilegios por defecto de sql/roles.sql.
CREATE TABLE IF NOT EXISTS exchange_rates (
    date DATE PRIMARY KEY,
    rate DOUBLE PRECISION NOT NULL CHECK (rate > 0)
);
