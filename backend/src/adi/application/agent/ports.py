"""Puertos del agente de tableros: el modelo, el servidor de herramientas MCP y el REST de filas."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    parameters: dict[str, Any]


@dataclass(frozen=True)
class ToolCall:
    id: str
    name: str
    arguments: str  # JSON crudo tal como lo devolvió el modelo


@dataclass(frozen=True)
class ToolOutcome:
    ok: bool
    data: dict[str, Any] | None = None
    error: str = ""


@dataclass
class ModelTurn:
    text: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
    # Telemetría del proveedor: tokens, costo (USD), modelo y proveedor que respondieron.
    usage: dict[str, Any] = field(default_factory=dict)


class ChatModel(Protocol):
    enabled: bool

    async def complete(self, messages: list[dict[str, Any]], tools: list[ToolSpec]) -> ModelTurn: ...


class ToolSession(Protocol):
    async def list_tools(self) -> list[ToolSpec]: ...

    async def call(self, name: str, arguments: dict[str, Any]) -> ToolOutcome: ...


class ToolServer(Protocol):
    """Abre una sesión MCP por ejecución (`async with server.session() as s`)."""

    def session(self) -> Any: ...


class QueryRows(Protocol):
    async def rows(self, query_id: str, page: int, page_size: int) -> dict[str, Any]: ...

    async def catalog(self) -> dict[str, Any]: ...


class ResponseCache(Protocol):
    """Caché clave → valor JSON con TTL. Debe fallar en silencio: un caché caído no rompe nada."""

    async def get(self, key: str) -> Any | None: ...

    async def set(self, key: str, value: Any, ttl: int) -> None: ...
