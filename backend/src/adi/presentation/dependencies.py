"""Composition root: único lugar donde se cablean las implementaciones concretas."""
from __future__ import annotations

from functools import lru_cache

from adi.application.agent.cache import CachedDashboardAgent
from adi.application.agent.ports import ResponseCache
from adi.application.agent.opinion import OpinionUseCase
from adi.application.agent.presets import PresetDashboardsUseCase
from adi.application.agent.use_cases import DashboardAgentUseCase
from adi.infrastructure.cache.memcached import MemcachedResponseCache, NullResponseCache
from adi.infrastructure.config import Settings
from adi.infrastructure.llm.openrouter import OpenRouterModel
from adi.infrastructure.mcp.query_client import McpQueryServer, QueryRestGateway


@lru_cache(maxsize=1)
def settings() -> Settings:
    return Settings()


@lru_cache(maxsize=1)
def _openrouter() -> OpenRouterModel:
    s = settings()
    return OpenRouterModel(s.openrouter_api_key, s.openrouter_model, s.openrouter_fallbacks, s.openrouter_base_url, zdr=s.openrouter_zdr)


@lru_cache(maxsize=1)
def _mcp() -> McpQueryServer:
    return McpQueryServer(settings().query_mcp_url, settings().query_api_key)


@lru_cache(maxsize=1)
def query_rest() -> QueryRestGateway:
    return QueryRestGateway(settings().query_api_url, settings().query_api_key)


@lru_cache(maxsize=1)
def response_cache() -> ResponseCache:
    url = settings().memcached_url
    return MemcachedResponseCache(url) if url else NullResponseCache()


def get_agent_use_case() -> CachedDashboardAgent:
    inner = DashboardAgentUseCase(model=_openrouter(), tools=_mcp())
    return CachedDashboardAgent(inner, response_cache(), settings().agent_cache_ttl)


@lru_cache(maxsize=1)
def get_presets_use_case() -> PresetDashboardsUseCase:
    return PresetDashboardsUseCase(tools=_mcp())


def get_opinion_use_case() -> OpinionUseCase:
    return OpinionUseCase(_openrouter(), query_rest(), response_cache())


def agent_enabled() -> bool:
    return _openrouter().enabled
