"""Modelo vía OpenRouter (API compatible con OpenAI chat completions + tools).

Modelo principal configurable y lista de respaldo: OpenRouter cambia de modelo si el primero
falla o no está disponible (`models`). Temperatura baja y tokens acotados: es un agente de
herramientas, no un conversador.
"""
from __future__ import annotations

import logging
from typing import Any

import httpx

from adi.application.agent.ports import ModelTurn, ToolCall, ToolSpec

log = logging.getLogger("nero.llm")


class OpenRouterModel:
    def __init__(self, api_key: str, model: str, fallbacks: tuple[str, ...] = (), base_url: str = "https://openrouter.ai/api/v1") -> None:
        self.enabled = bool(api_key)
        self._model = model
        self._fallbacks = [m for m in fallbacks if m and m != model][:2]
        self._client = httpx.AsyncClient(
            base_url=base_url.rstrip("/"),
            timeout=httpx.Timeout(45, connect=10),
            headers={
                "Authorization": f"Bearer {api_key}",
                "X-Title": "Nero datos Guatemala",
            },
        )

    async def complete(self, messages: list[dict[str, Any]], tools: list[ToolSpec]) -> ModelTurn:
        body: dict[str, Any] = {
            "model": self._model,
            "messages": messages,
            "tools": [{"type": "function", "function": {"name": t.name, "description": t.description, "parameters": t.parameters}}
                      for t in tools],
            "tool_choice": "auto",
            "temperature": 0.1,
            "max_tokens": 1200,
            # Sin datos del usuario para entrenamiento en proveedores que lo permiten.
            "provider": {"data_collection": "deny", "require_parameters": True},
        }
        if self._fallbacks:
            body["models"] = [self._model, *self._fallbacks]
        r = await self._client.post("/chat/completions", json=body)
        if r.status_code >= 400:
            log.warning("openrouter %s: %s", r.status_code, r.text[:300])
            r.raise_for_status()
        data = r.json()
        msg = (data.get("choices") or [{}])[0].get("message") or {}
        calls = [
            ToolCall(id=c.get("id") or f"call_{i}", name=c["function"]["name"], arguments=c["function"].get("arguments") or "{}")
            for i, c in enumerate(msg.get("tool_calls") or []) if c.get("function", {}).get("name")
        ]
        return ModelTurn(text=msg.get("content") or "", tool_calls=calls)
