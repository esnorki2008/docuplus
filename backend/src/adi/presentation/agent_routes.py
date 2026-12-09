"""Rutas del agente de tableros (OpenRouter + MCP `query`)."""
from __future__ import annotations

import json
import re
import time
from collections import defaultdict, deque
from collections.abc import AsyncIterator

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import StreamingResponse

from adi.application.agent.presets import PresetDashboardsUseCase
from adi.application.agent.sql_policy import MAX_PANEL_ROWS
from adi.application.agent.cache import CachedDashboardAgent
from adi.presentation import dependencies
from adi.application.agent.opinion import OpinionUseCase
from adi.presentation.schemas import AgentRequest, HealthResponse, OpinionRequest

router = APIRouter(prefix="/api")
QUERY_ID = re.compile(r"^[A-Za-z0-9-]{8,64}$")


class RateLimiter:
    """Ventana deslizante por IP en memoria: frena abuso y gasto de tokens."""

    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def allow(self, key: str, limit: int, window: float = 60.0) -> bool:
        now = time.monotonic()
        q = self._hits[key]
        while q and now - q[0] > window:
            q.popleft()
        if len(q) >= limit:
            return False
        q.append(now)
        return True


limiter = RateLimiter()


def _client_ip(request: Request) -> str:
    host = request.client.host if request.client else "?"
    # Detrás del nginx del frontend (red de docker) la IP real viene en X-Real-IP, que nginx
    # sobrescribe con $remote_addr; desde fuera de la red interna no se confía en ese header.
    if host.startswith(("172.", "10.", "192.168.")):
        return request.headers.get("x-real-ip", host)[:64]
    return host


@router.get("/health", response_model=HealthResponse)
def health() -> dict:
    return {"status": "ok", "agent": "Nero", "llm": dependencies.agent_enabled()}


@router.post("/agent")
async def agent(
    req: AgentRequest,
    request: Request,
    use_case: CachedDashboardAgent = Depends(dependencies.get_agent_use_case),
) -> StreamingResponse:
    if not limiter.allow(_client_ip(request), dependencies.settings().agent_rate_per_min):
        raise HTTPException(status_code=429, detail={"code": "rate_limited", "message": "Demasiadas consultas. Espera un minuto."})

    async def stream() -> AsyncIterator[bytes]:
        async for event in use_case.run(req.message, req.previous):
            yield f"data: {json.dumps(event, ensure_ascii=False, default=str)}\n\n".encode()
        yield b'data: {"type": "done"}\n\n'

    return StreamingResponse(stream(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@router.post("/agent/opinion")
async def opinion(
    req: OpinionRequest,
    request: Request,
    use_case: OpinionUseCase = Depends(dependencies.get_opinion_use_case),
) -> dict:
    """Comentario breve de Nero sobre el tablero en pantalla (null si no hay nada que decir)."""
    if not limiter.allow("op:" + _client_ip(request), dependencies.settings().agent_rate_per_min * 2):
        raise HTTPException(status_code=429, detail={"code": "rate_limited", "message": "Demasiadas consultas. Espera un minuto."})
    text = await use_case.run(req.title, [p.model_dump() for p in req.panels], req.mode)
    return {"opinion": text}


@router.get("/queries/{query_id}/rows")
async def rows(
    query_id: str,
    # Solo lo que se dibuja: una página de hasta MAX_PANEL_ROWS (las consultas ya son pequeñas).
    page: int = Query(1, ge=1, le=1),
    page_size: int = Query(MAX_PANEL_ROWS, ge=1, le=MAX_PANEL_ROWS),
) -> dict:
    if not QUERY_ID.match(query_id):
        raise HTTPException(status_code=422, detail={"code": "bad_id", "message": "query_id inválido."})
    try:
        return await dependencies.query_rest().rows(query_id, page, page_size)
    except httpx.HTTPStatusError as exc:
        code = exc.response.status_code
        if code == 404:
            raise HTTPException(404, {"code": "expired", "message": "La consulta no existe o caducó (24 h). Vuelve a preguntar."}) from exc
        raise HTTPException(502, {"code": "query_error", "message": "El servicio de datos devolvió un error."}) from exc
    except httpx.HTTPError as exc:
        raise HTTPException(503, {"code": "query_down", "message": "El servicio de datos no responde."}) from exc


@router.get("/catalog")
async def catalog() -> dict:
    try:
        return await dependencies.query_rest().catalog()
    except httpx.HTTPError as exc:
        raise HTTPException(503, {"code": "query_down", "message": "El servicio de datos no responde."}) from exc


@router.get("/dashboards/presets")
def presets(use_case: PresetDashboardsUseCase = Depends(dependencies.get_presets_use_case)) -> dict:
    return {"presets": use_case.list()}


@router.get("/dashboards/presets/{preset_id}")
async def preset(preset_id: str, use_case: PresetDashboardsUseCase = Depends(dependencies.get_presets_use_case)) -> dict:
    try:
        dash = await use_case.build(preset_id[:40])
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(503, {"code": "query_down", "message": "No pude armar el tablero: el servicio de datos no responde."}) from exc
    if dash is None:
        raise HTTPException(404, {"code": "not_found", "message": "Tablero no encontrado."})
    return {"dashboard": dash}
