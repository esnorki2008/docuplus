-- Tablas condensadas de estadísticas hospitalarias del sector privado (INE):
-- solo sumas agregadas de servicios externos e internos, nunca registros individuales.
-- Migración aditiva: el código anterior no la usa, así que el rollback del backend sigue siendo seguro.
CREATE TABLE IF NOT EXISTS hospital_tables (
    name TEXT PRIMARY KEY,
    data JSONB NOT NULL
);

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'miguate_writer') THEN
        GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE hospital_tables TO miguate_writer;
    END IF;
END
$$;
