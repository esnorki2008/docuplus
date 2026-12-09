-- Mensajes del formulario de /contacto (POST /api/v1/contact).
-- Migración aditiva: el código anterior no la usa, así que el rollback del backend sigue siendo seguro.
CREATE TABLE IF NOT EXISTS contact_messages (
    id          UUID PRIMARY KEY,
    name        VARCHAR(100) NOT NULL,
    email       VARCHAR(254) NOT NULL,
    phone       VARCHAR(30)  NOT NULL DEFAULT '',
    topic       VARCHAR(40)  NOT NULL,
    message     TEXT         NOT NULL CHECK (char_length(message) BETWEEN 10 AND 3000),
    consent     BOOLEAN      NOT NULL CHECK (consent = TRUE),
    created_at  TIMESTAMPTZ  NOT NULL
);

CREATE INDEX IF NOT EXISTS contact_messages_created_at_idx ON contact_messages (created_at DESC);

-- El servicio `api` (rol lector) solo puede INSERTAR mensajes: ni leerlos, ni cambiarlos, ni borrarlos.
-- La migración la corre el rol escritor (dueño de la tabla); si el rol lector no existe (pruebas, CI) se omite.
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'miguate_reader') THEN
        GRANT INSERT ON TABLE contact_messages TO miguate_reader;
    END IF;
END
$$;
