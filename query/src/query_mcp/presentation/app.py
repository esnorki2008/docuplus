"""App FastAPI: el servidor MCP (Streamable HTTP) en /mcp para el agente y un REST para el backend.

- /mcp                              → herramientas del agente (catálogo, peek, save_query)
- GET /api/v1/queries/{id}          → metadatos de una consulta guardada
- GET /api/v1/queries/{id}/rows     → la tabla completa, paginada (la pide el backend, no el LLM)
- GET /api/v1/datasets              → catálogo (depuración)
- GET /health

El SDK oficial de MCP entrega una app ASGI (Starlette) que se monta dentro de FastAPI. Su session
manager corre en el lifespan de FastAPI, porque Starlette no ejecuta el lifespan de apps montadas.
"""

from __future__ import annotations

import hmac
import logging
from contextlib import AsyncExitStack, asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import JSONResponse
from mcp.server.transport_security import TransportSecuritySettings
from starlette.types import ASGIApp, Receive, Scope, Send

from query_mcp.application.ports import DataGateway, SavedQueryRepository
from query_mcp.domain.errors import (
    DataSourceUnavailableError,
    InvalidArgumentError,
    QueryDomainError,
    SavedQueryNotFoundError,
)
from query_mcp.infrastructure.config import Settings

from . import presenters
from .dependencies import build_container
from .mcp_server import build_mcp_server

log = logging.getLogger(__name__)

PROTECTED_PREFIXES = ("/mcp", "/api/")


class ApiKeyMiddleware:
    """Exige `Authorization: Bearer <QUERY_API_KEY>` en /mcp y /api/. Sin llave configurada, no exige nada."""

    def __init__(self, app: ASGIApp, api_key: str) -> None:
        self.app = app
        self.expected = f"Bearer {api_key}".encode() if api_key else b""

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if self.expected and scope["type"] == "http" and scope["path"].startswith(PROTECTED_PREFIXES):
            supplied = dict(scope.get("headers") or []).get(b"authorization", b"")
            if not hmac.compare_digest(supplied, self.expected):
                await JSONResponse({"detail": "No autorizado"}, status_code=401)(scope, receive, send)
                return
        await self.app(scope, receive, send)


def _http_error(exc: QueryDomainError) -> HTTPException:
    if isinstance(exc, SavedQueryNotFoundError):
        return HTTPException(status_code=404, detail=str(exc))
    if isinstance(exc, InvalidArgumentError):
        return HTTPException(status_code=422, detail=str(exc))
    if isinstance(exc, DataSourceUnavailableError):
        return HTTPException(status_code=503, detail=str(exc))
    return HTTPException(status_code=400, detail=str(exc))


def create_app(
    settings: Settings | None = None,
    gateway: DataGateway | None = None,
    repository: SavedQueryRepository | None = None,
) -> FastAPI:
    settings = settings or Settings.from_env()
    pool = None
    if gateway is None or repository is None:
        from query_mcp.infrastructure.postgres import PostgresGateway, PostgresSavedQueryRepository, build_pool

        pool = build_pool(settings.database_url, settings.pool_min_size, settings.pool_max_size)
        gateway = gateway or PostgresGateway(pool, settings.statement_timeout_ms)
        repository = repository or PostgresSavedQueryRepository(pool, settings.statement_timeout_ms)

    container = build_container(settings, gateway, repository)
    mcp_server = build_mcp_server(container)
    mcp_app = mcp_server.streamable_http_app(
        streamable_http_path="/mcp",
        stateless_http=True,  # cada llamada del agente es independiente: escala sin sesiones pegajosas
        json_response=True,
        transport_security=TransportSecuritySettings(
            enable_dns_rebinding_protection=True,
            allowed_hosts=settings.allowed_hosts,
            allowed_origins=settings.allowed_origins,
        ),
        host="0.0.0.0",
    )

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        async with AsyncExitStack() as stack:
            if pool is not None:
                await pool.open(wait=False)
                stack.push_async_callback(pool.close)
            await stack.enter_async_context(mcp_server.session_manager.run())
            log.info("query MCP listo en /mcp")
            yield

    app = FastAPI(
        title="query · MCP de datos abiertos de Guatemala",
        version="0.2.0",
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url=None,
    )

    @app.get("/health")
    async def health() -> dict[str, Any]:
        if not await container.check_health.execute():
            raise HTTPException(status_code=503, detail={"status": "degraded", "database": False})
        return {"status": "ok", "database": True, "mcp": "/mcp"}

    @app.get("/api/v1/datasets")
    async def datasets() -> dict[str, Any]:
        try:
            return {"tables": await container.list_datasets.execute()}
        except QueryDomainError as exc:
            raise _http_error(exc) from exc

    @app.get("/api/v1/queries/{query_id}")
    async def saved_query(query_id: str) -> dict[str, Any]:
        try:
            saved = await container.get_saved_query.execute(query_id)
        except QueryDomainError as exc:
            raise _http_error(exc) from exc
        return presenters.saved_query(saved, container.limits.page_max_size)

    @app.get("/api/v1/queries/{query_id}/rows")
    async def saved_query_rows(
        query_id: str,
        page: int = Query(1, ge=1),
        page_size: int | None = Query(None, ge=1, description="Por defecto QUERY_PAGE_DEFAULT_SIZE"),
    ) -> dict[str, Any]:
        try:
            result = await container.fetch_page.execute(query_id, page, page_size)
        except QueryDomainError as exc:
            raise _http_error(exc) from exc
        return presenters.result_page(result)

    # Después de las rutas de FastAPI: lo que no casa con ellas lo atiende la app MCP (/mcp).
    app.mount("/", mcp_app)
    app.add_middleware(ApiKeyMiddleware, api_key=settings.api_key)
    return app
