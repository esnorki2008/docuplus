"""Configuración desde variables de entorno (las carga docker compose desde el .env raíz)."""
from __future__ import annotations

import os
from dataclasses import dataclass, field


def _list(value: str) -> tuple[str, ...]:
    return tuple(v.strip() for v in value.split(",") if v.strip())


@dataclass(frozen=True)
class Settings:
    openrouter_api_key: str = field(default_factory=lambda: os.getenv("OPENROUTER_API_KEY", "").strip())
    openrouter_model: str = field(default_factory=lambda: os.getenv("OPENROUTER_MODEL", "tencent/hy4-flash"))
    openrouter_fallbacks: tuple[str, ...] = field(
        default_factory=lambda: _list(os.getenv("OPENROUTER_FALLBACK_MODELS", "qwen/qwen4-35b-a3b,z-ai/glm-5.3-flash"))
    )
    openrouter_base_url: str = field(default_factory=lambda: os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1"))
    query_mcp_url: str = field(default_factory=lambda: os.getenv("QUERY_MCP_URL", "http://query:8000/mcp"))
    query_api_url: str = field(default_factory=lambda: os.getenv("QUERY_API_URL", "http://query:8000"))
    query_api_key: str = field(default_factory=lambda: os.getenv("QUERY_API_KEY", "").strip())
    agent_rate_per_min: int = field(default_factory=lambda: int(os.getenv("AGENT_RATE_PER_MIN", "6")))
    # Solo proveedores con retención cero de datos (OpenRouter `provider.zdr`).
    openrouter_zdr: bool = field(default_factory=lambda: os.getenv("OPENROUTER_ZDR", "true").lower() not in ("0", "false", "no"))
    memcached_url: str = field(default_factory=lambda: os.getenv("MEMCACHED_URL", "").strip())
    # Por debajo de las 24 h que query conserva las consultas guardadas.
    agent_cache_ttl: int = field(default_factory=lambda: min(int(os.getenv("AGENT_CACHE_TTL_S", "21600")), 82800))
