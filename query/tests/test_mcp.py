"""Flujo completo: el agente (cliente MCP oficial) guarda una consulta y el backend la pagina por REST."""

import pytest
from fastapi.testclient import TestClient
from mcp import Client

from query_mcp.infrastructure.config import Settings
from query_mcp.infrastructure.memory import InMemorySavedQueryRepository
from query_mcp.presentation.app import create_app
from query_mcp.presentation.dependencies import build_container
from query_mcp.presentation.mcp_server import build_mcp_server

from .fakes import FakeGateway

pytestmark = pytest.mark.anyio

SETTINGS = Settings(database_url="postgresql://unused", allowed_hosts=["testserver"], allowed_origins=[])
EXPECTED_TOOLS = {"list_datasets", "describe_table", "get_relationships", "peek_query", "save_query", "get_saved_query"}
MCP_HEADERS = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"}


def _server(repo=None):
    return build_mcp_server(build_container(SETTINGS, FakeGateway(), repo or InMemorySavedQueryRepository()))


async def test_tools_listed_with_honest_annotations():
    async with Client(_server()) as client:
        tools = {t.name: t for t in (await client.list_tools()).tools}
    assert set(tools) == EXPECTED_TOOLS
    assert not tools["save_query"].annotations.read_only_hint
    assert all(t.annotations.read_only_hint for name, t in tools.items() if name != "save_query")


async def test_agent_peeks_then_saves_without_receiving_full_table():
    async with Client(_server()) as client:
        peek = await client.call_tool("peek_query", {"sql": "SELECT * FROM x ORDER BY 1", "sample_rows": 3})
        assert not peek.is_error
        assert peek.structured_content["total_rows"] == 250
        assert len(peek.structured_content["sample"]) == 3

        saved = await client.call_tool("save_query", {"sql": "SELECT * FROM x ORDER BY 1", "title": "Demo"})
        assert not saved.is_error
        body = saved.structured_content
        assert body["rows_endpoint"] == f"/api/v1/queries/{body['query_id']}/rows"
        assert "rows" not in body  # el agente solo recibe metadatos

        bad = await client.call_tool("peek_query", {"sql": "DROP TABLE stations"})
        assert bad.is_error and "lectura" in bad.content[0].text


def _initialize_payload():
    return {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "test", "version": "0"}},
    }


def test_backend_pages_a_saved_query_over_rest():
    repo = InMemorySavedQueryRepository()
    app = create_app(SETTINGS, FakeGateway(), repo)
    with TestClient(app) as http:
        assert http.get("/health").json()["database"] is True
        assert http.post("/mcp", json=_initialize_payload(), headers=MCP_HEADERS).status_code == 200

        call = {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {"name": "save_query", "arguments": {"sql": "SELECT * FROM x", "title": "Demo"}},
        }
        saved = http.post("/mcp", json=call, headers=MCP_HEADERS).json()["result"]["structuredContent"]

        meta = http.get(f"/api/v1/queries/{saved['query_id']}").json()
        assert meta["total_rows"] == 250

        page = http.get(saved["rows_endpoint"], params={"page": 3, "page_size": 100}).json()
        assert len(page["rows"]) == 50 and page["total_pages"] == 3 and page["has_next"] is False
        assert page["columns"][0] == {"name": "departamento", "type": "text"}

        assert http.get(saved["rows_endpoint"], params={"page_size": 99999}).status_code == 422
        assert http.get("/api/v1/queries/00000000-0000-0000-0000-000000000000/rows").status_code == 404


def test_health_reports_database_down():
    app = create_app(SETTINGS, FakeGateway(healthy=False), InMemorySavedQueryRepository())
    with TestClient(app) as http:
        assert http.get("/health").status_code == 503


def test_api_key_protects_mcp_and_rest_but_not_health():
    settings = Settings(database_url="postgresql://unused", api_key="s3cret", allowed_hosts=["testserver"])
    app = create_app(settings, FakeGateway(), InMemorySavedQueryRepository())
    with TestClient(app) as http:
        assert http.get("/health").status_code == 200
        assert http.post("/mcp", json=_initialize_payload(), headers=MCP_HEADERS).status_code == 401
        assert http.get("/api/v1/datasets").status_code == 401
        authed = {**MCP_HEADERS, "Authorization": "Bearer s3cret"}
        assert http.post("/mcp", json=_initialize_payload(), headers=authed).status_code == 200
