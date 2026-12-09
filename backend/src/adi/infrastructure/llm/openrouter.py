"""Modelo vía OpenRouter (API compatible con OpenAI chat completions + tools).

Modelo principal configurable y lista de respaldo: OpenRouter cambia de modelo si el primero
falla o no está disponible (`models`). Temperatura baja y tokens acotados: es un agente de
herramientas, no un conversador.

Privacidad: por defecto solo se enruta a endpoints con retención cero de datos (`zdr`) y que
no usan los prompts para entrenar (`data_collection: deny`). Si ningún proveedor ZDR sirve el
modelo, OpenRouter devuelve error en vez de mandar los datos a uno que retiene.
"""
from __future__ import annotations

import logging
from typing import Any

import httpx

from adi.application.agent.ports import ModelTurn, ToolCall, ToolSpec

log = logging.getLogger("nero.llm")


class OpenRouterModel:
    def __init__(self, api_key: str, model: str, fallbacks: tuple[str, ...] = (), base_url: str = "https://openrouter.ai/api/v1",
                 zdr: bool = True, temperature: float = 0.1) -> None:
        self.enabled = bool(api_key)
        self.model = model
        self.zdr = zdr
        self.temperature = temperature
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

    async def complete(self, messages: list[dict[str, Any]], tools: list[ToolSpec],
                       *, max_tokens: int = 1200, reasoning: dict[str, Any] | None = None) -> ModelTurn:
        body: dict[str, Any] = {
            "model": self._model,
            "messages": messages,
            "temperature": self.temperature,
            "max_tokens": max_tokens,
            # Privacidad: retención cero y sin entrenamiento con los prompts.
            "provider": {"zdr": self.zdr, "data_collection": "deny", "require_parameters": True},
            # Tokens y costo reales de cada llamada (para medir costo por consulta).
            "usage": {"include": True},
        }
        if reasoning is not None:  # p. ej. {"effort": "low"} para respuestas cortas
            body["reasoning"] = reasoning
        if tools:  # sin herramientas (p. ej. la opinión) no se manda la lista vacía
            body["tools"] = [{"type": "function", "function": {"name": t.name, "description": t.description, "parameters": t.parameters}}
                             for t in tools]
            body["tool_choice"] = "auto"
        if self._fallbacks:
            body["models"] = [self._model, *self._fallbacks]
        r = await self._client.post("/chat/completions", json=body)
        if r.status_code == 404 and "requested parameters" in r.text:
            # Algunos endpoints ZDR (p. ej. Claude en Bedrock) no declaran todos los parámetros:
            # se reintenta sin exigirlos, conservando ZDR y data_collection=deny.
            body["provider"] = {**body["provider"], "require_parameters": False}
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
        u = data.get("usage") or {}
        usage = {
            "prompt_tokens": int(u.get("prompt_tokens") or 0),
            "completion_tokens": int(u.get("completion_tokens") or 0),
            "cost": float(u.get("cost") or 0.0),
            "model": str(data.get("model") or ""),
            "provider": str(data.get("provider") or ""),
        }
        return ModelTurn(text=msg.get("content") or "", tool_calls=calls, usage=usage)
