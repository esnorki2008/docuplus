"""Esquemas HTTP (pydantic): frontera de la capa de presentación."""
from __future__ import annotations

from pydantic import BaseModel, Field


class AgentRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=1000)  # la guardia corta a 500
    previous: list[str] = Field(default_factory=list, max_length=5)  # solo preguntas del usuario


class HealthResponse(BaseModel):
    status: str
    agent: str
    llm: bool
