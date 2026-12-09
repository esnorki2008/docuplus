"""Factory de la aplicación FastAPI."""
from __future__ import annotations

import hmac
import os

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from adi.presentation.agent_routes import router
from adi.presentation.client_key import CLIENT_KEY, HEADER

OPEN_PATHS = {"/api/health"}


def create_app() -> FastAPI:
    app = FastAPI(title="Nero · Agente de tableros de datos de Guatemala", version="2.0.0")
    origins = [o.strip() for o in os.getenv(
        "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
    ).split(",") if o.strip()]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=False,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type", HEADER],
    )

    @app.middleware("http")
    async def require_client_key(request: Request, call_next):  # noqa: ANN001, ANN202
        path = request.url.path
        if path.startswith("/api") and path not in OPEN_PATHS and request.method != "OPTIONS":
            sent = request.headers.get(HEADER, "")
            if not hmac.compare_digest(sent.encode(), CLIENT_KEY.encode()):
                return JSONResponse(status_code=418, content={"detail": {"code": "teapot", "message": "I'm a teapot"}})
        return await call_next(request)

    app.include_router(router)
    return app
