"""Configuración leída del entorno (12-factor). Ningún secreto va en el código."""

from __future__ import annotations

import os
from dataclasses import dataclass, field


def _int(name: str, default: int) -> int:
    raw = os.getenv(name, "").strip()
    return int(raw) if raw else default


def _list(name: str, default: str) -> list[str]:
    return [item.strip() for item in os.getenv(name, default).split(",") if item.strip()]


@dataclass(frozen=True, slots=True)
class Settings:
    database_url: str
    api_key: str = ""
    peek_default_rows: int = 5
    peek_max_rows: int = 20
    page_default_size: int = 100
    page_max_size: int = 1000
    saved_ttl_hours: int = 24
    statement_timeout_ms: int = 5000
    pool_min_size: int = 1
    pool_max_size: int = 5
    allowed_hosts: list[str] = field(default_factory=list)
    allowed_origins: list[str] = field(default_factory=list)

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            database_url=os.getenv("DATABASE_URL", "postgresql://query_mcp:query_dev@localhost:5433/datos"),
            api_key=os.getenv("QUERY_API_KEY", ""),
            peek_default_rows=_int("QUERY_PEEK_DEFAULT_ROWS", 5),
            peek_max_rows=_int("QUERY_PEEK_MAX_ROWS", 20),
            page_default_size=_int("QUERY_PAGE_DEFAULT_SIZE", 100),
            page_max_size=_int("QUERY_PAGE_MAX_SIZE", 1000),
            saved_ttl_hours=_int("QUERY_SAVED_TTL_HOURS", 24),
            statement_timeout_ms=_int("QUERY_STATEMENT_TIMEOUT_MS", 5000),
            pool_min_size=_int("DB_POOL_MIN", 1),
            pool_max_size=_int("DB_POOL_MAX", 5),
            # Hosts aceptados en /mcp (protección contra DNS rebinding del SDK MCP).
            allowed_hosts=_list("QUERY_ALLOWED_HOSTS", "localhost:*,127.0.0.1:*,query:*"),
            allowed_origins=_list("QUERY_ALLOWED_ORIGINS", "http://localhost:*,http://127.0.0.1:*"),
        )
