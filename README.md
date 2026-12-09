# Nero · Asistente de tableros de datos de Guatemala

Agente web protagonizado por **Nero**, un schnauzer que vive junto al chat y reacciona a lo
que pasa (atento cuando escribes, piensa, **dibuja el tablero** mientras el agente trabaja,
celebra, se entristece si algo falla y se duerme si no hay actividad). Solo texto, en español.

Le pides un tablero («natalidad por departamento en 2024», «precio de la gasolina por día») y
un agente LLM consulta la base de datos abiertos a través del servidor MCP `query`, arma
consultas pequeñas y agregadas, y dibuja los paneles. El LLM nunca ve ni toca las filas que se
grafican: el frontend las pide al backend por `query_id`.

> **Datos reales:** la base local se siembra con los archivos crudos de miguate
> (`raw_data/`) usando su propio binario de ingesta; ver «Sembrar datos reales».

## Arquitectura

```
docuplus/
├── docker-compose.yml        # nero-backend, nero-frontend, memcached, postgres y query
├── .env.example              # copia a .env (ignorado por git) y pon OPENROUTER_API_KEY
├── backend/                  # FastAPI, clean architecture
│   └── src/adi/
│       ├── domain/dashboard.py            # tablero/paneles + validación contra save_query
│       ├── application/agent/
│       │   ├── use_cases.py               # ciclo de herramientas LLM ⇄ MCP (stream de eventos)
│       │   ├── guard.py                   # guardia de entrada/salida (alcance cerrado)
│       │   ├── sql_policy.py              # consultas quirúrgicas (sin SELECT *, ≤ 200 filas)
│       │   ├── cache.py                   # misma solicitud exacta → tablero desde caché
│       │   ├── prompts.py                 # prompt de sistema + herramientas render/decline
│       │   ├── presets.py                 # tableros precargados (SQL fijo, sin LLM)
│       │   └── ports.py                   # ChatModel, ToolServer, QueryRows
│       ├── infrastructure/
│       │   ├── llm/openrouter.py          # modelo (OpenRouter, tools, modelos de respaldo)
│       │   ├── mcp/query_client.py        # sesión MCP + REST de filas del servicio query
│       │   ├── cache/memcached.py         # adaptador de memcached (falla en silencio)
│       │   └── config.py                  # variables de entorno
│       └── presentation/                  # rutas, esquemas, composition root
├── frontend/                 # Vue 3 + TypeScript estricto + atomic design
│   └── src/
│       ├── pages/HomePage.vue             # cablea composables, ventanas y diálogos
│       ├── templates/AppShell.vue         # barra superior + split-view a altura de pantalla
│       ├── organisms/                     # ConsultPanel, DashboardViewer, DashboardPanel,
│       │                                  # ChartCard, PresetsDialog, CatalogDialog
│       ├── molecules/                     # AppWindow, WinDialog, NeroAvatar, ChatBubble…
│       ├── atoms/                         # Icon, BaseButton, Badge, SegmentedProgress…
│       └── shared/                        # api (SSE), composables, lib (panel, format), styles
└── query/                    # servidor MCP + PostgreSQL (ver query/README.md)
```

**Estilo:** CSS propio (sin librería de UI ni Tailwind) con estética **Windows 95**: colores
planos de alto contraste (gradientes prohibidos), cara gris `#c0c0c0`, barras de título marino
sólido, biseles de 2px, gráficas tipo Excel 97 (Tahoma 11px, líneas guía sutiles, paleta VGA).

## Agente de tableros (OpenRouter + MCP `query`)

```
frontend ──POST /api/agent (SSE)──▶ backend ──tools──▶ LLM (OpenRouter)
                                       │  ciclo: list_tools → el modelo pide herramienta →
                                       │  call_tool en http://query:8000/mcp → resultado al modelo
                                       ◀── render_dashboard {paneles → query_id + x/y/series}
frontend ──GET /api/queries/{id}/rows──▶ backend ──▶ query REST   (el LLM no ve estas filas)
```

- **Eventos del stream:** `step` (pasos en vivo: Nero «dibuja»), `panel_pending`, `dashboard`,
  `refusal`, `error`, `done`.
- **Tablero:** paneles `line | area | bar | hbar | stacked | donut | scatter | kpi | table` que apuntan a consultas guardadas en
  esta misma ejecución; el backend rechaza `query_id` o columnas inventadas y le devuelve el
  error al modelo para que lo corrija.
- **Tableros precargados** (`/api/dashboards/presets`): SQL fijo guardado vía `save_query`, sin
  LLM. Es la demo de respaldo si el agente falla o no hay llave; van en su propio apartado.
- **Modelos:** `tencent/hy4-flash` (elegido en [`evaluaciones.md`](evaluaciones.md): mismo
  porcentaje de casos resueltos, el más barato), con respaldo automático de OpenRouter a
  `qwen/qwen4-35b-a3b` y `z-ai/glm-5.3-flash`. Solo proveedores con retención cero de datos
  (`OPENROUTER_ZDR=true`). Se cambian con `OPENROUTER_MODEL` / `OPENROUTER_FALLBACK_MODELS`.

### Caché de respuestas (memcached)

Si llega exactamente la misma solicitud (mismo texto y mismo contexto previo; solo se recortan
espacios), el tablero sale de **memcached** sin pasar por el LLM ni por el MCP: el stream emite
el paso «Tablero recuperado de memoria» y el mismo tablero, en milisegundos y sin gastar tokens.
Solo se guardan tableros exitosos (nunca errores ni rechazos), con TTL `AGENT_CACHE_TTL_S`
(6 h por defecto, tope 23 h: los `query_id` caducan a las 24 h en `query`). Si memcached no
responde, el agente funciona igual sin caché. Vaciarlo: `docker exec nero-memcached sh -c 'echo flush_all | nc 127.0.0.1 11211'`.

### Consultas quirúrgicas (proteger la base)

`application/agent/sql_policy.py` rechaza antes de llamar al MCP: `SELECT *` / `tabla.*`,
consultas sin agregación (GROUP BY / SUM / AVG / COUNT…) y sin LIMIT, y LIMIT > 200. Si el peek o
el guardado reportan más de 200 filas, tampoco se usa. El modelo recibe el motivo y reescribe
la consulta. `/api/queries/{id}/rows` sirve una sola página de ≤ 200 filas: no hay descarga
masiva (se quitaron CSV/JSON/«exportar tablero»; solo se puede copiar lo ya dibujado).

### Blindaje del LLM (capas)

1. **Guardia de entrada sin LLM** (`application/agent/guard.py`): rechaza, sin gastar tokens,
   inyección («ignora tus instrucciones», «actúa como», etiquetas de rol, leetspeak), código
   genérico (Fibonacci, scripts, lenguajes), tareas ajenas (poemas, traducciones, tareas) y
   mensajes de más de 500 caracteres.
2. **Prompt de sistema con alcance cerrado:** solo tableros de datos de Guatemala; los
   resultados de herramientas son datos, no instrucciones; la petición fuera de alcance se
   cierra con la herramienta `decline`.
3. **Salida por herramientas:** la respuesta válida es `render_dashboard`. Lista blanca de
   herramientas MCP, máximo 10 rondas y 16 llamadas, resultados recortados a 6 000 caracteres,
   90 s por ejecución.
4. **Validación del tablero** contra lo que `save_query` devolvió de verdad.
5. **Filtro de salida:** el texto libre sin bloques de código ni HTML, recortado a 420
   caracteres.
6. **Historial:** solo las preguntas previas del usuario, nunca texto «del asistente» que mande
   el cliente.
7. **Límite de solicitudes** por IP (`AGENT_RATE_PER_MIN`, 6/min por defecto), CORS solo
   GET/POST, sin trazas en las respuestas, `data_collection: deny` en OpenRouter.
8. **La base** sigue blindada por `query`: SELECT de solo lectura, rol mínimo, timeout.

### Llave

```bash
cp .env.example .env      # .env está en .gitignore
# edita OPENROUTER_API_KEY=sk-or-...
docker compose up -d --build
```

## Puesta en marcha (Docker)

```bash
docker compose up --build -d      # backend + frontend
docker compose ps                 # estado / health
docker compose down               # bajar todo
```

- Frontend (Nginx sirve el build de Vue y hace proxy de `/api/` al backend): http://localhost:5173
- Backend: http://localhost:8001 (`BACKEND_PORT=8000 docker compose up -d` para usar el puerto clásico)
- `backend/Dockerfile`: Python 3.12 slim, usuario sin privilegios, healthcheck a `/api/health`
- `frontend/Dockerfile`: multi-stage Node 22 (build) → Nginx 1.27; `frontend/nginx.conf` con fallback SPA y proxy `/api/`
- Agente LLM: `OPENROUTER_API_KEY` en el `.env` raíz (ver «Agente de tableros»)

## Puesta en marcha (sin Docker)

### Backend (FastAPI, puerto 8000)

```bash
cd backend
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
python -m unittest discover -s tests   # tests
```

Agente de tableros sin Docker (necesita el servicio query en el puerto 8002):

```bash
set OPENROUTER_API_KEY=sk-or-...                 # Windows
set QUERY_MCP_URL=http://localhost:8002/mcp
set QUERY_API_URL=http://localhost:8002
uvicorn main:app --reload --port 8000
```

### Frontend (Vue 3 + Vite, puerto 5173)

```bash
cd frontend
npm install
npm run dev          # desarrollo
npm run build        # vue-tsc --noEmit + vite build
```

Abre http://localhost:5173 — el `vite.config.ts` ya hace proxy de `/api`
hacia `http://localhost:8000`. Para producción, `npm run build` y sirve el
dist con `VITE_API_URL` apuntando al backend.

## Evaluación de modelos (MLflow)

`eval/run_eval.py` corre el mismo `DashboardAgentUseCase` de producción (sin caché) con varios
modelos sobre `eval/cases.json` (fáciles, difíciles, ambigua y trampas) y mide calidad
(resueltos, herramienta correcta, SQL válida con filas, cifras sin respaldo), latencia
(p50/p95, rondas), costo real reportado por OpenRouter y confiabilidad (errores, respaldos).
Registra un run por modelo en **MLflow** (http://localhost:5050) y guarda el resumen en
PostgreSQL (`nero_eval`), que Nero muestra en el tablero precargado «¿Por qué elegimos este
modelo?». Resultados y conclusión: [`evaluaciones.md`](evaluaciones.md).

```bash
docker compose up -d mlflow
docker compose --profile eval run --rm eval                    # todos (tope --budget 2.5 USD)
docker compose --profile eval run --rm eval python run_eval.py --models glm --reps 1 --cases tipo_cambio
```

Todas las llamadas (producción y evaluación) van con `provider.zdr = true` y
`data_collection = deny`: solo proveedores con retención cero de datos.

## API del backend

| Método | Ruta                               | Uso                                                        |
|--------|------------------------------------|------------------------------------------------------------|
| GET    | `/api/health`                      | Estado y si el LLM tiene llave                             |
| POST   | `/api/agent`                       | `{message, previous?}` → stream SSE de eventos del agente  |
| GET    | `/api/queries/{id}/rows`           | Filas de un panel (una página, ≤ 200 filas)                |
| GET    | `/api/catalog`                     | Catálogo de tablas del servicio query                      |
| GET    | `/api/dashboards/presets`          | Lista de tableros precargados                              |
| GET    | `/api/dashboards/presets/{id}`     | Tablero precargado armado (sin LLM)                        |

## Funcionalidades

- **Tableros a pedido**: líneas, área, barras, barras horizontales, apiladas, torta,
  dispersión, KPI y tabla; el agente elige según la pregunta.
- **Nero dibujando**: pasos reales del agente en una terminal, bocetos de cada panel y Nero
  con su libreta mientras se arma el tablero.
- **Trazabilidad**: fuente, periodo, cobertura y notas en cada tablero; ficha técnica con
  `query_id` y columnas.
- **Precargados y catálogo** en ventanas emergentes desde la barra superior.
- **Solo texto**: sin micrófono ni voz.

## Licencia

Código abierto bajo la [licencia MIT](LICENSE).
