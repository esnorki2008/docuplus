-- Tablas condensadas de defunciones (INE, Estadísticas Vitales): solo sumas, nunca registros.
-- Migración aditiva: el código anterior no la usa, así que el rollback del backend sigue siendo seguro.
CREATE TABLE IF NOT EXISTS death_tables (
    name TEXT PRIMARY KEY,
    data JSONB NOT NULL
);
