# query · servidor MCP de datos abiertos de Guatemala

Servidor **MCP** (Model Context Protocol) hecho con **FastAPI** y clean architecture. Permite que un
agente LLM del backend arme consultas SQL sobre PostgreSQL, que pueden unir varios datasets, sin que
la tabla completa pase nunca por su contexto.

La base tiene la misma estructura que `miguate` (migraciones `0001`–`0010` copiadas tal cual), pero
con **datos falsos** de demostración: licencias `DEMO-*`, marcas `MARCA DEMO *` y cifras inventadas.

## Flujo

```
Usuario ─▶ frontend ─▶ backend ─▶ agente LLM ──MCP──▶ query
                                     │  1. list_datasets / describe_table / get_relationships
                                     │  2. peek_query   (pocas filas + total + advertencias)
                                     │  3. save_query   ─▶ query_id
                                     ◀──── query_id + resumen breve
           backend ──REST──▶ query  GET /api/v1/queries/{query_id}/rows?page=&page_size=
frontend ◀── páginas (columnas + filas) ── backend          (el LLM ya no participa)
```

1. **Explorar.** `list_datasets` muestra el catálogo. `describe_table` da las columnas, 3 filas de
   ejemplo y las relaciones de una tabla. `get_relationships` da las llaves para unir datasets, las
   convenciones de valores y consultas de ejemplo.
2. **Peek.** `peek_query` corre el SELECT y devuelve solo una muestra (5 filas por defecto, 20 como
   máximo), el total de filas y advertencias: columnas con nombre repetido, cero filas, columnas
   vacías, falta de ORDER BY o un resultado demasiado grande. Los textos y JSON largos llegan
   recortados.
3. **Guardar.** `save_query` vuelve a validar la consulta, comprueba que se puede paginar y la guarda
   en `query_app.saved_queries`. Devuelve `query_id`, columnas, total y `rows_endpoint`. Las
   consultas caducan a las 24 h (`QUERY_SAVED_TTL_HOURS`).
4. **Paginar.** El backend pide la tabla completa por REST con el `query_id`.

### Cruzar datasets

Las tablas condensadas de miguate (`*_tables`, JSON) se exponen como **vistas planas** en el esquema
`query_views` (`births_department`, `vehicle_brands`, `population_department`…). Todas se unen con
SQL normal mediante las llaves `year`, `date`, `departamento` (MAYÚSCULAS sin tildes),
`codigo_departamento` (`'01'`) y `codigo_municipio` (`'DDMM'` = `population_municipal.codigo`).

```sql
SELECT p.departamento, p.population, b.births, d.deaths,
       round(b.births * 1000.0 / p.population, 2) AS birth_rate_per_1000
FROM query_views.population_department p
JOIN query_views.births_department b USING (year, codigo_departamento)
JOIN query_views.deaths_department d USING (year, codigo_departamento)
WHERE p.year = 2024
ORDER BY birth_rate_per_1000 DESC
```

## Herramientas MCP (`/mcp`, Streamable HTTP, sin estado)

| Herramienta         | Devuelve                                                          | ¿Escribe?                  |
|---------------------|-------------------------------------------------------------------|----------------------------|
| `list_datasets`     | tablas y vistas: tipo, descripción, fuente, filas, llaves de unión | no                         |
| `describe_table`    | columnas con tipo, 3 filas de ejemplo y relaciones                | no                         |
| `get_relationships` | pares de JOIN, convenciones y consultas de ejemplo                | no                         |
| `peek_query`        | muestra, total, advertencias y `ready_to_save`                    | no                         |
| `save_query`        | `query_id`, columnas, total y `rows_endpoint`                     | solo el registro de la consulta |
| `get_saved_query`   | metadatos de una consulta guardada (sin filas)                    | no                         |

## REST para el backend

| Método | Ruta                                  | Uso                                                        |
|--------|---------------------------------------|------------------------------------------------------------|
| GET    | `/api/v1/queries/{id}`                | metadatos (título, columnas con tipo, total, caducidad)    |
| GET    | `/api/v1/queries/{id}/rows`           | `?page=1&page_size=100` (máx. `QUERY_PAGE_MAX_SIZE`=1000)  |
| GET    | `/api/v1/datasets`                    | catálogo (depuración)                                      |
| GET    | `/health`                             | estado de la base (sin llave)                              |

Respuesta de `/rows`:

```json
{
  "query_id": "…", "title": "Natalidad y mortalidad por departamento, 2024",
  "columns": [{"name": "departamento", "type": "text"}, {"name": "births", "type": "int8"}],
  "rows": [["SACATEPEQUEZ", 6250], ["QUETZALTENANGO", 21600]],
  "page": 1, "page_size": 100, "total_rows": 3, "total_pages": 1, "has_next": false,
  "expires_at": "…"
}
```

Las filas van como **arreglos** en el orden de `columns`: es más compacto y no se pierden columnas
con el mismo nombre. Los `type` (`text`, `int8`, `numeric`, `date`…) permiten al frontend formatear.
El orden de paginación es estable: se usa el `ORDER BY` de la consulta o, si no tiene, se ordena
por todas las columnas. `404` = no existe o caducó; `422` = página o tamaño inválidos; `503` = la
base no responde.

Si `QUERY_API_KEY` está definida, `/mcp` y `/api/` exigen `Authorization: Bearer <llave>`. El
frontend no debe llamar a `query` directamente: pasa por el backend, que guarda la llave.

### Cliente MCP desde el backend (Python, SDK `mcp` 2.x)

```python
from mcp import Client

async with Client("http://query:8000/mcp") as client:
    tools = (await client.list_tools()).tools        # pásalas al LLM como herramientas
    result = await client.call_tool("peek_query", {"sql": "SELECT …"})
    result.structured_content                         # dict con la muestra
```

## Seguridad (defensa en capas)

1. **Regla del dominio** (`sql_guard.py`): una sola instrucción SELECT/WITH. Bloquea DML/DDL,
   `SELECT INTO`, `FOR UPDATE`, `$$`, funciones peligrosas (`pg_sleep`, `pg_read_file`,
   `set_config`…) y el esquema interno `query_app`.
2. **Transacción READ ONLY** con `statement_timeout` (5 s) en cada lectura.
3. **Rol `query_mcp`**: solo SELECT sobre el catálogo y `query_views`; solo INSERT/SELECT/DELETE
   sobre `query_app.saved_queries`. `default_transaction_read_only = on`. Sin acceso a
   `contact_messages` (datos personales).
4. La protección contra DNS rebinding del SDK MCP solo acepta los hosts de `QUERY_ALLOWED_HOSTS`.

## Arquitectura

```
query/
├── Dockerfile · main.py · pyproject.toml · requirements.txt · .env.example
├── db/init/                         # docker-entrypoint-initdb.d de postgres (orden alfabético)
│   ├── 0001…0010_*.sql              # migraciones de miguate, sin cambios
│   ├── 0080_query_views.sql         # vistas planas para unir datasets (incl. vehicle_lines, accident_brands)
│   ├── 0085_query_app.sql           # consultas guardadas
│   ├── 0090_roles.sh                # rol query_mcp (mínimo privilegio)
│   └── 0100_seed_demo.sql           # datos FALSOS
├── src/query_mcp/
│   ├── domain/          entities · catalog (lista blanca + relaciones) · sql_guard · sampling · errors
│   ├── application/     ports (DataGateway, SavedQueryRepository) · use_cases
│   ├── infrastructure/  config · postgres/gateway (psycopg 3 async) · memory (repo en memoria)
│   └── presentation/    mcp_server (herramientas) · app (FastAPI + REST) · presenters · dependencies
└── tests/               sql_guard · use_cases · mcp (cliente MCP oficial + TestClient), sin red ni BD
```

Las dependencias apuntan hacia adentro: `presentation → application → domain`, y `infrastructure`
implementa los puertos. Solo `presentation` conoce FastAPI y MCP.

## Puesta en marcha

Todo se levanta desde el `docker-compose.yml` de la raíz:

```bash
docker compose up -d --build            # backend, frontend, postgres y query
docker compose up -d --build postgres query
curl http://localhost:8002/health
```

- MCP: `http://localhost:8002/mcp` (desde otro contenedor: `http://query:8000/mcp`)
- Swagger del REST: `http://localhost:8002/docs`
- Postgres: `127.0.0.1:5433`, base `datos`
- Los scripts de `db/init` solo corren con el volumen vacío. Para recargar el seed:
  `docker compose rm -sf postgres && docker volume rm nero_postgres_data && docker compose up -d postgres`.

Tests (sin Docker):

```bash
cd query
pip install -r requirements.txt pytest anyio httpx
python -m pytest
```
