"""Serialización compartida por las herramientas MCP y el REST del backend."""

from __future__ import annotations

from typing import Any

from query_mcp.domain.entities import ColumnInfo, PeekReport, ResultPage, SavedQuery

ROWS_PATH = "/api/v1/queries/{id}/rows"


def columns(cols: tuple[ColumnInfo, ...]) -> list[dict[str, str]]:
    return [{"name": c.name, "type": c.data_type} for c in cols]


def peek_report(report: PeekReport) -> dict[str, Any]:
    return {
        "columns": columns(report.columns),
        "sample": [list(r) for r in report.sample],
        "sample_size": len(report.sample),
        "total_rows": report.total_rows,
        "warnings": list(report.warnings),
        "ready_to_save": report.ready_to_save,
    }


def saved_query(saved: SavedQuery, page_max_size: int) -> dict[str, Any]:
    return {
        "query_id": str(saved.id),
        "title": saved.title,
        "description": saved.description,
        "columns": columns(saved.columns),
        "total_rows": saved.total_rows,
        "paginated_by": "ORDER BY de la consulta" if not saved.order_by_all else "todas las columnas",
        "rows_endpoint": ROWS_PATH.format(id=saved.id),
        "page_max_size": page_max_size,
        "created_at": saved.created_at.isoformat(),
        "expires_at": saved.expires_at.isoformat(),
    }


def result_page(page: ResultPage) -> dict[str, Any]:
    q = page.query
    return {
        "query_id": str(q.id),
        "title": q.title,
        "columns": columns(q.columns),
        "rows": [list(r) for r in page.rows],
        "page": page.page,
        "page_size": page.page_size,
        "total_rows": q.total_rows,
        "total_pages": page.total_pages,
        "has_next": page.has_next,
        "expires_at": q.expires_at.isoformat(),
    }
