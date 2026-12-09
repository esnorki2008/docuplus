"""Servidor MCP `query`: herramientas para que un agente LLM arme consultas sobre los datos abiertos.

El agente explora el catálogo, une datasets, revisa una muestra (peek) y guarda la consulta. Lo
que devuelve al backend es un `query_id`; el backend pagina el resultado completo por REST y el
frontend lo renderiza. La tabla completa nunca pasa por el contexto del agente.

Las herramientas son finas: no validan nada por su cuenta, llaman al caso de uso y traducen
los errores del dominio a ToolError (el cliente MCP los recibe como `is_error` con el mensaje).
"""


from typing import Annotated, Any

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import Field

from query_mcp.domain.errors import QueryDomainError

from . import presenters
from .dependencies import Container

INSTRUCTIONS = """\
Datos abiertos de Guatemala en PostgreSQL (solo lectura). Tu trabajo es armar UNA consulta SQL que
responda la pregunta del usuario y entregarle al backend su query_id. Flujo:
1. list_datasets → qué tablas y vistas hay. Prefiere las vistas query_views.* (ya planas).
2. describe_table → columnas, tipos, 3 filas de ejemplo y con qué se une.
3. get_relationships → llaves para unir datasets, convenciones y consultas de ejemplo.
4. peek_query → prueba tu SELECT: verás pocas filas, el total y advertencias. Corrige y repite
   hasta que no haya advertencias graves.
5. save_query → guarda la consulta validada y devuelve query_id. Responde al backend con ese
   query_id y un resumen breve; el backend paginará la tabla completa para el frontend.
Reglas: nunca copies filas de la muestra como si fueran el resultado completo; no inventes cifras;
pon alias únicos a las columnas y un ORDER BY explícito; cita la fuente (public.source_meta).
"""

READ_ONLY = ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)
# save_query escribe solo el registro de la consulta (no toca los datos), y cada llamada crea un id nuevo.
SAVES_QUERY = ToolAnnotations(read_only_hint=False, destructive_hint=False, idempotent_hint=False, open_world_hint=False)

SQL_FIELD = Field(description="Una sola consulta SELECT (o WITH ... SELECT) de PostgreSQL. Puede unir varias tablas y vistas.")


async def _guard(coro):
    try:
        return await coro
    except QueryDomainError as exc:
        raise ToolError(str(exc)) from exc


def build_mcp_server(container: Container) -> MCPServer:
    server = MCPServer(name="query", title="Query · datos abiertos de Guatemala", instructions=INSTRUCTIONS, version="0.2.0")
    limits = container.limits

    @server.tool(annotations=READ_ONLY)
    async def list_datasets() -> dict[str, Any]:
        """Catálogo: cada tabla o vista con su dataset, tipo (view, relational, condensed, meta), descripción, fuente, filas y llaves de unión."""
        return {"tables": await _guard(container.list_datasets.execute())}

    @server.tool(annotations=READ_ONLY)
    async def describe_table(
        table: Annotated[str, Field(description="Nombre de la tabla o vista, p. ej. query_views.births_department")],
    ) -> dict[str, Any]:
        """Columnas con tipo, 3 filas de ejemplo (para ver el formato de los valores) y relaciones de una tabla o vista."""
        return await _guard(container.describe_table.execute(table))

    @server.tool(annotations=READ_ONLY)
    async def get_relationships(
        table: Annotated[str | None, Field(description="Opcional: solo las relaciones de esta tabla o vista")] = None,
    ) -> dict[str, Any]:
        """Cómo unir datasets: pares de tablas, llaves del JOIN, convenciones de valores y consultas de ejemplo."""
        return await _guard(container.get_relationships.execute(table))

    @server.tool(annotations=READ_ONLY)
    async def peek_query(
        sql: Annotated[str, SQL_FIELD],
        sample_rows: Annotated[
            int | None,
            Field(description=f"Filas de muestra (por defecto {limits.peek_default_rows}, máximo {limits.peek_max_rows})", ge=1),
        ] = None,
    ) -> dict[str, Any]:
        """Prueba una consulta sin traer la tabla completa: columnas con tipo, unas filas de muestra, total de filas y advertencias."""
        report = await _guard(container.peek_query.execute(sql, sample_rows))
        return presenters.peek_report(report)

    @server.tool(annotations=SAVES_QUERY)
    async def save_query(
        sql: Annotated[str, SQL_FIELD],
        title: Annotated[str, Field(description="Título para el usuario, p. ej. 'Natalidad por departamento, 2024'", max_length=200)],
        description: Annotated[str, Field(description="Qué muestra la tabla y de qué fuente sale")] = "",
    ) -> dict[str, Any]:
        """Guarda una consulta ya revisada con peek_query y devuelve su query_id para que el backend pagine el resultado completo."""
        saved = await _guard(container.save_query.execute(sql, title, description))
        return presenters.saved_query(saved, limits.page_max_size)

    @server.tool(annotations=READ_ONLY)
    async def get_saved_query(
        query_id: Annotated[str, Field(description="El query_id que devolvió save_query")],
    ) -> dict[str, Any]:
        """Metadatos de una consulta guardada (título, columnas, total de filas, caducidad). No devuelve filas."""
        saved = await _guard(container.get_saved_query.execute(query_id))
        return presenters.saved_query(saved, limits.page_max_size)

    return server
