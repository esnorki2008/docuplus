import pytest

from query_mcp.domain.errors import UnsafeQueryError
from query_mcp.domain.sql_guard import ensure_read_only


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT * FROM capital_prices",
        "select date, regular from capital_prices where date > '2026-11-01';",
        "WITH x AS (SELECT 1 AS n) SELECT n FROM x",
        "SELECT nombre FROM stations WHERE nombre ILIKE '%delete%'",  # palabra dentro de un literal
        "SELECT 'it''s; fine' AS t",
        "-- comentario\nSELECT 1",
        "(SELECT 1) UNION ALL (SELECT 2)",
    ],
)
def test_accepts_read_only_queries(sql):
    assert ensure_read_only(sql)


@pytest.mark.parametrize(
    "sql",
    [
        "",
        "   ",
        "DELETE FROM stations",
        "SELECT 1; DROP TABLE stations",
        "UPDATE stations SET nombre = 'x'",
        "SELECT * INTO copia FROM stations",
        "WITH d AS (DELETE FROM stations RETURNING *) SELECT * FROM d",
        "SELECT pg_sleep(10)",
        "SELECT pg_read_file('/etc/passwd')",
        "SELECT * FROM stations FOR UPDATE",
        "SELECT $$x$$",
        "SELECT 'sin cerrar",
        "SET statement_timeout = 0",
        "COPY stations TO STDOUT",
        "EXPLAIN ANALYZE SELECT 1",
    ],
)
def test_rejects_unsafe_queries(sql):
    with pytest.raises(UnsafeQueryError):
        ensure_read_only(sql)


def test_strips_trailing_semicolons():
    assert ensure_read_only("SELECT 1 ;; ") == "SELECT 1"


@pytest.mark.parametrize(
    ("sql", "expected"),
    [
        ("SELECT * FROM t ORDER BY a", True),
        ("SELECT * FROM (SELECT * FROM t ORDER BY a) s", False),
        ("SELECT a, row_number() OVER (ORDER BY a) FROM t", False),
        ("SELECT 'order by' FROM t", False),
        ("WITH x AS (SELECT 1 ORDER BY 1) SELECT * FROM x ORDER BY 1", True),
    ],
)
def test_detects_top_level_order_by(sql, expected):
    from query_mcp.domain.sql_guard import has_top_level_order_by

    assert has_top_level_order_by(sql) is expected


@pytest.mark.parametrize("sql", [
    "SELECT name, setting FROM pg_settings",
    "SELECT usename, query FROM pg_stat_activity",
    "SELECT table_name FROM information_schema.tables",
    "SELECT relname FROM pg_catalog.pg_class",
    "SELECT version()",
    "SELECT current_user",
    "SELECT 'pg_class'::regclass",
    "SELECT query_to_xml('select 1', true, true, '')",
])
def test_rejects_system_catalogs_and_server_info(sql):
    with pytest.raises(UnsafeQueryError):
        ensure_read_only(sql)


def test_allows_data_columns_with_similar_names():
    ensure_read_only("SELECT year, user_count, versions FROM query_views.accidents_year")
