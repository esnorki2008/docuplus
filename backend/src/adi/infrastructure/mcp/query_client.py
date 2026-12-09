"""Adaptadores hacia el servicio `query`: sesión MCP (herramientas) y REST (filas paginadas)."""
from __future__ import annotations

import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import httpx
from mcp import Client
from mcp.client.streamable_http import create_mcp_http_client, streamable_http_client

from adi.application.agent.ports import ToolOutcome, ToolSpec


class _Session:
    def __init__(self, client: Client) -> None:
        self._client = client

    async def list_tools(self) -> list[ToolSpec]:
        result = await self._client.list_tools()
        return [ToolSpec(name=t.name, description=(t.description or "")[:600], parameters=t.input_schema or {"type": "object"})
                for t in result.tools]

    async def call(self, name: str, arguments: dict[str, Any]) -> ToolOutcome:
        result = await self._client.call_tool(name, arguments)
        text = " ".join(getattr(c, "text", "") for c in (result.content or []))
        if result.is_error:
            return ToolOutcome(ok=False, error=text or "Error de la herramienta.")
        data = result.structured_content
        if data is None:
            try:
                data = json.loads(text)
            except ValueError:
                data = {"text": text[:4000]}
        if isinstance(data, dict) and set(data) == {"result"} and isinstance(data["result"], dict):
            data = data["result"]
        return ToolOutcome(ok=True, data=data if isinstance(data, dict) else {"result": data})


class McpQueryServer:
    def __init__(self, url: str, api_key: str = "") -> None:
        self._url = url
        self._headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}

    @asynccontextmanager
    async def session(self) -> AsyncIterator[_Session]:
        transport = streamable_http_client(self._url, http_client=create_mcp_http_client(headers=self._headers))
        async with Client(transport, read_timeout_seconds=20) as client:
            yield _Session(client)


class QueryRestGateway:
    def __init__(self, base_url: str, api_key: str = "") -> None:
        headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
        self._client = httpx.AsyncClient(base_url=base_url.rstrip("/"), headers=headers, timeout=10)

    async def rows(self, query_id: str, page: int, page_size: int) -> dict[str, Any]:
        r = await self._client.get(f"/api/v1/queries/{query_id}/rows", params={"page": page, "page_size": page_size})
        r.raise_for_status()
        return r.json()

    async def catalog(self) -> dict[str, Any]:
        r = await self._client.get("/api/v1/datasets")
        r.raise_for_status()
        return r.json()
