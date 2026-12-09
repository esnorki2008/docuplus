-- Tablas condensadas de construcciones particulares (INE): solo sumas, nunca registros.
-- Migración aditiva: el código anterior no la usa, así que el rollback del backend sigue siendo seguro.
CREATE TABLE IF NOT EXISTS construction_tables (
    name TEXT PRIMARY KEY,
    data JSONB NOT NULL
);

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'miguate_writer') THEN
        GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE construction_tables TO miguate_writer;
    END IF;
END
$$;
