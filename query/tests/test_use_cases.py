from datetime import UTC, datetime, timedelta

import pytest

from query_mcp.application.use_cases import (
    DescribeTable,
    FetchPage,
    GetRelationships,
    GetSavedQuery,
    Limits,
    ListDatasets,
    PeekQuery,
    SaveQuery,
)
from query_mcp.domain import catalog
from query_mcp.domain.errors import (
    InvalidArgumentError,
    SavedQueryNotFoundError,
    UnknownTableError,
    UnsafeQueryError,
)
from query_mcp.infrastructure.memory import InMemorySavedQueryRepository

from .fakes import FakeGateway

pytestmark = pytest.mark.anyio
LIMITS = Limits(peek_default_rows=5, peek_max_rows=20, page_default_size=100, page_max_size=1000)


async def test_catalog_lists_views_first_and_hides_personal_data():
    tables = await ListDatasets(FakeGateway()).execute()
    names = [t["table"] for t in tables]
    assert names == catalog.table_names()
    assert names[0].startswith("query_views.")
    assert not any("contact_messages" in n for n in names)


async def test_every_relationship_points_to_catalog_tables():
    known = set(catalog.table_names())
    for rel in catalog.RELATIONSHIPS:
        assert rel.left in known and rel.right in known, rel


async def test_describe_accepts_short_names_and_rejects_unknown():
    described = await DescribeTable(FakeGateway(), LIMITS).execute("births_department")
    assert described["table"] == "query_views.births_department"
    assert described["relationships"] and len(described["sample"]) == 3
    with pytest.raises(UnknownTableError):
        await DescribeTable(FakeGateway(), LIMITS).execute("contact_messages")


async def test_relationships_include_examples_and_filter_by_table():
    everything = await GetRelationships().execute()
    assert everything["examples"] and everything["conventions"]
    only = await GetRelationships().execute("public.capital_prices")
    assert only["relationships"] and all("capital_prices" in (r["left"] + r["right"]) for r in only["relationships"])


async def test_peek_caps_sample_and_reports_warnings():
    peek = PeekQuery(FakeGateway(), LIMITS)
    report = await peek.execute("SELECT * FROM x", sample_rows=500)
    assert len(report.sample) == 20 and report.total_rows == 250
    assert report.order_by_all and report.ready_to_save
    assert any("ORDER BY" in w for w in report.warnings)

    ordered = await peek.execute("SELECT * FROM x ORDER BY births DESC")
    assert not ordered.order_by_all and len(ordered.sample) == 5

    dup = await peek.execute("SELECT 'duplicada'")
    assert not dup.ready_to_save and any("repetido" in w for w in dup.warnings)

    empty = await peek.execute("SELECT 'vacia'")
    assert not empty.ready_to_save

    long_json = await peek.execute("SELECT 'largo'")
    assert str(long_json.sample[0][0]).startswith("<JSON objeto")

    with pytest.raises(UnsafeQueryError):
        await peek.execute("DELETE FROM stations")
    with pytest.raises(UnsafeQueryError):
        await peek.execute("SELECT * FROM query_app.saved_queries")


async def test_save_then_page_through_the_full_result():
    gateway, repo = FakeGateway(), InMemorySavedQueryRepository()
    saved = await SaveQuery(gateway, repo, LIMITS).execute("SELECT * FROM x;", "  Natalidad 2024 ")
    assert saved.title == "Natalidad 2024" and saved.total_rows == 250 and saved.sql == "SELECT * FROM x"

    fetch = FetchPage(gateway, repo, LIMITS)
    first = await fetch.execute(str(saved.id), page=1, page_size=100)
    last = await fetch.execute(str(saved.id), page=3, page_size=100)
    assert len(first.rows) == 100 and first.has_next and first.total_pages == 3
    assert len(last.rows) == 50 and not last.has_next
    assert gateway.page_calls[-1]["offset"] == 200 and gateway.page_calls[-1]["order_by_all"] is True

    with pytest.raises(InvalidArgumentError):
        await fetch.execute(str(saved.id), page=1, page_size=5000)
    with pytest.raises(InvalidArgumentError):
        await fetch.execute(str(saved.id), page=0)


async def test_save_rejects_duplicates_and_missing_title():
    save = SaveQuery(FakeGateway(), InMemorySavedQueryRepository(), LIMITS)
    with pytest.raises(InvalidArgumentError):
        await save.execute("SELECT 'duplicada'", "Título")
    with pytest.raises(InvalidArgumentError):
        await save.execute("SELECT 1", "   ")


async def test_saved_queries_expire():
    now = [datetime(2026, 12, 8, tzinfo=UTC)]
    repo = InMemorySavedQueryRepository(clock=lambda: now[0])
    saved = await SaveQuery(FakeGateway(), repo, LIMITS, clock=lambda: now[0]).execute("SELECT 1", "t")
    assert await GetSavedQuery(repo).execute(str(saved.id))
    now[0] += timedelta(hours=25)
    with pytest.raises(SavedQueryNotFoundError):
        await GetSavedQuery(repo).execute(str(saved.id))
    with pytest.raises(SavedQueryNotFoundError):
        await GetSavedQuery(repo).execute("no-es-un-uuid")
