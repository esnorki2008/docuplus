-- Estado propio del servidor MCP `query`: las consultas que el agente valida y guarda.
-- El backend las pagina por REST con su id; el agente nunca recibe la tabla completa.
CREATE SCHEMA IF NOT EXISTS query_app;

CREATE TABLE IF NOT EXISTS query_app.saved_queries (
    id UUID PRIMARY KEY,
    title VARCHAR(200) NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    sql TEXT NOT NULL CHECK (char_length(sql) BETWEEN 1 AND 8000),
    -- [{"name": ..., "type": ...}] en el orden del SELECT.
    columns JSONB NOT NULL,
    total_rows BIGINT NOT NULL CHECK (total_rows >= 0),
    -- true: la consulta no trae ORDER BY propio y se pagina ordenando por todas sus columnas.
    order_by_all BOOLEAN NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    expires_at TIMESTAMPTZ NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_saved_queries_expires_at ON query_app.saved_queries (expires_at);
