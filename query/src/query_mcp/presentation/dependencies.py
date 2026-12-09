"""Composition root: une los casos de uso con los adaptadores concretos."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta

from query_mcp.application.ports import DataGateway, SavedQueryRepository
from query_mcp.application.use_cases import (
    CheckHealth,
    DescribeTable,
    FetchPage,
    GetRelationships,
    GetSavedQuery,
    Limits,
    ListDatasets,
    PeekQuery,
    SaveQuery,
)
from query_mcp.infrastructure.config import Settings


@dataclass(frozen=True, slots=True)
class Container:
    limits: Limits
    list_datasets: ListDatasets
    describe_table: DescribeTable
    get_relationships: GetRelationships
    peek_query: PeekQuery
    save_query: SaveQuery
    get_saved_query: GetSavedQuery
    fetch_page: FetchPage
    check_health: CheckHealth


def build_container(settings: Settings, gateway: DataGateway, repository: SavedQueryRepository) -> Container:
    limits = Limits(
        peek_default_rows=settings.peek_default_rows,
        peek_max_rows=settings.peek_max_rows,
        page_default_size=settings.page_default_size,
        page_max_size=settings.page_max_size,
        saved_ttl=timedelta(hours=settings.saved_ttl_hours),
    )
    return Container(
        limits=limits,
        list_datasets=ListDatasets(gateway),
        describe_table=DescribeTable(gateway, limits),
        get_relationships=GetRelationships(),
        peek_query=PeekQuery(gateway, limits),
        save_query=SaveQuery(gateway, repository, limits),
        get_saved_query=GetSavedQuery(repository),
        fetch_page=FetchPage(gateway, repository, limits),
        check_health=CheckHealth(gateway),
    )
