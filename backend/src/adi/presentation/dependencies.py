"""Composition root: único lugar donde se cablean las implementaciones concretas."""
from __future__ import annotations

from functools import lru_cache

from adi.application.agent.presets import PresetDashboardsUseCase
from adi.application.agent.use_cases import DashboardAgentUseCase
from adi.infrastructure.config import Settings
from adi.infrastructure.llm.openrouter import OpenRouterModel
from adi.infrastructure.mcp.query_client import McpQueryServer, QueryRestGateway


@lru_cache(maxsize=1)
def settings() -> Settings:
    return Settings()


@lru_cache(maxsize=1)
def _openrouter() -> OpenRouterModel:
    s = settings()
    return OpenRouterModel(s.openrouter_api_key, s.openrouter_model, s.openrouter_fallbacks, s.openrouter_base_url)


@lru_cache(maxsize=1)
def _mcp() -> McpQueryServer:
    return McpQueryServer(settings().query_mcp_url, settings().query_api_key)


@lru_cache(maxsize=1)
def query_rest() -> QueryRestGateway:
    return QueryRestGateway(settings().query_api_url, settings().query_api_key)


def get_agent_use_case() -> DashboardAgentUseCase:
    return DashboardAgentUseCase(model=_openrouter(), tools=_mcp())


@lru_cache(maxsize=1)
def get_presets_use_case() -> PresetDashboardsUseCase:
    return PresetDashboardsUseCase(tools=_mcp())


def agent_enabled() -> bool:
    return _openrouter().enabled
