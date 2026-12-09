#!/bin/sh
# Rol `query_mcp` del servidor MCP (mínimo privilegio). Lo corre la imagen oficial de Postgres en
# el primer arranque (docker-entrypoint-initdb.d), después de las migraciones de miguate y de los
# esquemas query_views / query_app.
#   - Datos: solo SELECT sobre las tablas del catálogo y las vistas planas.
#   - query_app.saved_queries: SELECT, INSERT, DELETE (guardar y caducar consultas validadas).
#   - `contact_messages` NO se concede: tiene datos personales y el LLM no debe leerlos.
set -eu

: "${QUERY_DB_PASSWORD:?Defina QUERY_DB_PASSWORD}"

psql -v ON_ERROR_STOP=1 \
     --username "$POSTGRES_USER" \
     --dbname "$POSTGRES_DB" \
     -v role_password="$QUERY_DB_PASSWORD" \
     -v dbname="$POSTGRES_DB" <<'EOSQL'
SELECT format('CREATE ROLE query_mcp LOGIN PASSWORD %L', :'role_password')
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'query_mcp')
\gexec

GRANT CONNECT ON DATABASE :"dbname" TO query_mcp;
GRANT USAGE ON SCHEMA public, query_views, query_app TO query_mcp;
REVOKE ALL ON ALL TABLES IN SCHEMA public FROM query_mcp;

GRANT SELECT ON TABLE
    public.capital_prices,
    public.stations,
    public.station_reports,
    public.station_rejected,
    public.exchange_rates,
    public.population_municipal,
    public.vehicle_tables,
    public.accident_tables,
    public.birth_tables,
    public.death_tables,
    public.construction_tables,
    public.hospital_tables,
    public.source_meta,
    public.dataset_snapshots,
    public.ingest_runs,
    public.fuel_pois,
    public.station_locations,
    public.location_searches,
    public.location_candidates,
    public.station_locations_revision
TO query_mcp;

GRANT SELECT ON ALL TABLES IN SCHEMA query_views TO query_mcp;
GRANT SELECT, INSERT, DELETE ON TABLE query_app.saved_queries TO query_mcp;

-- Las vistas corren con los permisos de su dueño, así que una vista sobre contact_messages
-- filtraría datos: por eso query_views nunca debe leerla (no la lee ninguna).

-- Defensa extra: por defecto cada transacción del rol es de solo lectura (el servidor abre
-- READ WRITE solo para guardar en query_app) y nada corre más de 10 s.
ALTER ROLE query_mcp SET default_transaction_read_only = on;
ALTER ROLE query_mcp SET statement_timeout = '10s';
ALTER ROLE query_mcp SET search_path = query_views, public;
EOSQL
