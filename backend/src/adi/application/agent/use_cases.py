"""Ciclo de herramientas del agente: el backend hace de puente entre el LLM y el MCP `query`.

El LLM nunca ve una URL interna ni filas completas: solo muestras (peek) y metadatos. La salida
válida es un tablero cuyos paneles apuntan a `query_id` guardados en esta misma ejecución.
"""
from __future__ import annotations

import asyncio
import json
import logging
import time
from collections.abc import AsyncIterator
from typing import Any

from adi.domain.dashboard import DashboardError, SavedQueryRef, auto_dashboard, build_dashboard

from .guard import NO_DASHBOARD, REFUSAL, REFUSAL_BY_REASON, SUGGESTIONS, check_message, clean_reply
from .ports import ChatModel, ToolServer, ToolSpec
from .prompts import DECLINE_TOOL, RENDER_TOOL, STEP_TEXT, SYSTEM_PROMPT
from .sql_policy import check_sql, too_many_rows

log = logging.getLogger("nero.agent")

MAX_ROUNDS = 10
MAX_TOOL_CALLS = 16
TOOL_RESULT_CHARS = 6000
DEADLINE_S = 90
# Herramientas MCP permitidas (lista blanca: si `query` agrega otra, el agente no la ve).
NOTE_USE_TOOLS = (
    "[Nota del sistema] No respondas con texto. Si hay datos: guarda 1 a 4 consultas con "
    "save_query y llama render_dashboard. Si no hay datos para la pregunta: llama decline."
)
NOTE_FEW_ROUNDS = (
    "[Nota del sistema] Quedan 3 rondas. Deja de explorar: guarda ya con save_query lo que "
    "probaste y llama render_dashboard en la siguiente respuesta."
)
MCP_TOOLS = {"list_datasets", "describe_table", "get_relationships", "peek_query", "save_query", "get_saved_query"}

Event = dict[str, Any]


def _err(code: str, message: str) -> Event:
    return {"type": "error", "code": code, "message": message, "suggestions": SUGGESTIONS}


def _step_text(name: str, args: dict[str, Any]) -> str:
    template = STEP_TEXT.get(name, name)
    try:
        return template.format(table=str(args.get("table", ""))[:60], title=str(args.get("title", ""))[:60])
    except (KeyError, IndexError):
        return template


def _wrap_tool_result(payload: dict[str, Any]) -> str:
    text = json.dumps(payload, ensure_ascii=False, default=str)
    if len(text) > TOOL_RESULT_CHARS:
        text = text[:TOOL_RESULT_CHARS] + '…"(recortado)"'
    return text


class DashboardAgentUseCase:
    def __init__(self, model: ChatModel, tools: ToolServer) -> None:
        self._model = model
        self._tools = tools

    async def run(self, message: str, previous: list[str] | None = None) -> AsyncIterator[Event]:
        verdict = check_message(message)
        if not verdict.allowed:
            yield {"type": "refusal", "reason": verdict.reason, "message": REFUSAL_BY_REASON[verdict.reason],
                   "suggestions": SUGGESTIONS}
            return
        if not self._model.enabled:
            yield _err("llm_disabled", "El agente no tiene llave de OpenRouter configurada. Usa los tableros precargados.")
            return

        # Solo preguntas previas del usuario (nunca texto "del asistente" que mande el cliente).
        context = [p.strip()[:300] for p in (previous or [])[-3:] if p.strip() and check_message(p).allowed]
        user = message.strip()
        if context:
            user = "Preguntas anteriores (contexto): " + " | ".join(context) + "\nPregunta actual: " + user

        messages: list[dict[str, Any]] = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user},
        ]
        saved: dict[str, SavedQueryRef] = {}
        started = time.monotonic()
        calls = 0
        nudged = False
        yield {"type": "step", "tool": "start", "text": "Leyendo tu pregunta"}

        try:
            async with self._tools.session() as session:
                mcp_specs = [t for t in await session.list_tools() if t.name in MCP_TOOLS]
                specs: list[ToolSpec] = [*mcp_specs, RENDER_TOOL, DECLINE_TOOL]

                for _round in range(MAX_ROUNDS):
                    if time.monotonic() - started > DEADLINE_S:
                        break
                    if _round == MAX_ROUNDS - 3:
                        # Antes de quedarse sin rondas: que deje de explorar y entregue.
                        messages.append({"role": "user", "content": NOTE_FEW_ROUNDS})
                    turn = await asyncio.wait_for(self._model.complete(messages, specs), timeout=45)
                    if not turn.tool_calls:
                        dash = auto_dashboard(message, saved) if saved else None
                        if dash:
                            yield {"type": "dashboard", "dashboard": dash.to_dict(), "reply": clean_reply(turn.text) or (dash.summary or dash.title)}
                            return
                        if not nudged:
                            # Respondió con texto (a veces su plan o la SQL) en vez de usar herramientas:
                            # se le recuerda una vez el formato de salida.
                            nudged = True
                            messages.append({"role": "assistant", "content": (turn.text or "")[:600] or "(sin texto)"})
                            messages.append({"role": "user", "content": NOTE_USE_TOOLS})
                            continue
                        text = clean_reply(turn.text)
                        if not text or text == REFUSAL:
                            text = NO_DASHBOARD
                        yield {"type": "reply", "message": text, "suggestions": SUGGESTIONS}
                        return

                    messages.append({
                        "role": "assistant", "content": turn.text or None,
                        "tool_calls": [{"id": c.id, "type": "function",
                                        "function": {"name": c.name, "arguments": c.arguments}} for c in turn.tool_calls],
                    })
                    for call in turn.tool_calls:
                        calls += 1
                        try:
                            args = json.loads(call.arguments or "{}")
                            if not isinstance(args, dict):
                                raise ValueError
                        except ValueError:
                            messages.append(self._tool_msg(call.id, {"error": "Argumentos JSON inválidos."}))
                            continue
                        yield {"type": "step", "tool": call.name, "text": _step_text(call.name, args)}

                        if call.name == "render_dashboard":
                            try:
                                dash = build_dashboard(args, saved)
                            except DashboardError as exc:
                                messages.append(self._tool_msg(call.id, {"error": str(exc)}))
                                continue
                            yield {"type": "dashboard", "dashboard": dash.to_dict(), "reply": (dash.summary or dash.title)}
                            return
                        if call.name == "decline":
                            reason = "no_data" if args.get("reason") == "no_data" else "off_topic"
                            text = clean_reply(str(args.get("message", ""))) or REFUSAL
                            yield {"type": "refusal", "reason": reason, "message": text, "suggestions": SUGGESTIONS}
                            return
                        if call.name not in MCP_TOOLS or calls > MAX_TOOL_CALLS:
                            messages.append(self._tool_msg(call.id, {"error": "Herramienta no permitida o límite alcanzado. Llama a render_dashboard."}))
                            continue

                        if call.name in ("peek_query", "save_query"):
                            reason = check_sql(str(args.get("sql", "")))
                            if reason:
                                yield {"type": "step", "tool": call.name, "text": "Ajustando la consulta (muy amplia)", "warn": True}
                                messages.append(self._tool_msg(call.id, {"error": reason}))
                                continue
                        outcome = await session.call(call.name, args)
                        if not outcome.ok:
                            yield {"type": "step", "tool": call.name, "text": "Corrigiendo la consulta", "warn": True}
                            messages.append(self._tool_msg(call.id, {"error": outcome.error[:800]}))
                            continue
                        data = outcome.data or {}
                        big = too_many_rows(data.get("total_rows")) if call.name in ("peek_query", "save_query") else None
                        if big:
                            yield {"type": "step", "tool": call.name, "text": "Demasiadas filas: resumiendo", "warn": True}
                            messages.append(self._tool_msg(call.id, {"error": big}))
                            continue
                        if call.name == "save_query" and "query_id" in data:
                            ref = SavedQueryRef.from_tool(data)
                            saved[ref.query_id] = ref
                            yield {"type": "panel_pending", "query_id": ref.query_id, "title": ref.title,
                                   "total_rows": ref.total_rows}
                        if call.name == "peek_query":
                            yield {"type": "step", "tool": "peek_result",
                                   "text": f"{data.get('total_rows', '?')} filas · {len(data.get('warnings') or [])} advertencias"}
                        messages.append(self._tool_msg(call.id, data))

                # Se acabaron las rondas o el tiempo.
                dash = auto_dashboard(message, saved) if saved else None
                if dash:
                    yield {"type": "dashboard", "dashboard": dash.to_dict(), "reply": (dash.summary or dash.title)}
                else:
                    yield _err("timeout", "El agente no terminó a tiempo. Prueba una pregunta más concreta o un tablero precargado.")
        except asyncio.TimeoutError:
            yield _err("timeout", "El modelo tardó demasiado en responder. Intenta de nuevo o usa un tablero precargado.")
        except Exception:  # noqa: BLE001 - nunca filtrar trazas al usuario
            log.exception("agent run failed")
            yield _err("agent_failed", "No pude completar la consulta (servicio de datos o modelo no disponible).")

    @staticmethod
    def _tool_msg(call_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        return {"role": "tool", "tool_call_id": call_id, "content": _wrap_tool_result(payload)}
