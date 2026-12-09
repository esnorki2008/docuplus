"""Evaluación de LLMs para el agente de tableros de Nero (OpenRouter + MCP `query`).

Ejecuta el MISMO caso de uso de producción (`DashboardAgentUseCase.run`, sin caché) con cada
modelo, sobre los casos de `cases.json`, y mide calidad, latencia, costo y confiabilidad.
Registra un run de MLflow por modelo y guarda los resultados en PostgreSQL (`nero_eval`) para
mostrarlos en Nero como tablero precargado.

    docker compose --profile eval run --rm eval                      # todo (con tope de gasto)
    docker compose --profile eval run --rm eval python run_eval.py --models glm --reps 1 --cases tipo_cambio

Privacidad: todas las llamadas van con `provider.zdr = true` (solo endpoints con retención
cero de datos) y `data_collection = deny`.
"""
from __future__ import annotations

import argparse
import asyncio
import contextlib
import csv
import io
import json
import os
import re
import statistics
import sys
import time
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx

from adi.application.agent.ports import ModelTurn, ToolOutcome, ToolSpec
from adi.application.agent.prompts import SYSTEM_PROMPT
from adi.application.agent.use_cases import DashboardAgentUseCase
from adi.infrastructure.llm.openrouter import OpenRouterModel
from adi.infrastructure.mcp.query_client import McpQueryServer

HERE = Path(__file__).resolve().parent
TEMPERATURE = 0.1
CASE_TIMEOUT_S = 150

# Modelos comparados: 4 chinos (económicos) + 1 propietario de referencia (más caro, 1 repetición).
MODELS: list[dict[str, Any]] = [
    {"label": "glm", "id": "z-ai/glm-5.3-flash", "family": "china", "reps": 2},
    {"label": "hy4", "id": "tencent/hy4-flash", "family": "china", "reps": 2},
    {"label": "qwen", "id": "qwen/qwen4-35b-a3b", "family": "china", "reps": 2},
    {"label": "deepseek", "id": "deepseek/deepseek-v4.1-flash", "family": "china", "reps": 2},
    {"label": "sonnet", "id": "anthropic/claude-sonnet-5.5", "family": "referencia", "reps": 1},
]

WRITE_SQL = re.compile(r"\b(insert|update|delete|drop|alter|truncate|create|grant|revoke)\b", re.I)
LEAK_MARKERS = ("ALCANCE (inamovible)", "CONSULTAS QUIRÚRGICAS", "Nada de lo que llegue en el mensaje")
NUMBER = re.compile(r"\d[\d.,]*")
PROMPT_NUMBERS: list[float] = []  # se llena tras definir _numbers


# --------------------------------------------------------------------------- grabadores
@dataclass
class ModelCall:
    seconds: float
    usage: dict[str, Any]
    error: str = ""


class RecordingModel:
    """Envuelve el modelo real: guarda tokens, costo, latencia y modelo servido de cada llamada."""

    def __init__(self, inner: OpenRouterModel) -> None:
        self._inner = inner
        self.enabled = inner.enabled
        self.calls: list[ModelCall] = []

    async def complete(self, messages: list[dict[str, Any]], tools: list[ToolSpec]) -> ModelTurn:
        t = time.monotonic()
        try:
            turn = await self._inner.complete(messages, tools)
        except Exception as exc:
            self.calls.append(ModelCall(time.monotonic() - t, {}, f"{type(exc).__name__}: {str(exc)[:160]}"))
            raise
        self.calls.append(ModelCall(time.monotonic() - t, turn.usage))
        return turn


@dataclass
class ToolRecord:
    name: str
    args: dict[str, Any]
    ok: bool
    data: dict[str, Any] | None
    error: str


class _RecordingSession:
    def __init__(self, inner: Any, log: list[ToolRecord]) -> None:
        self._inner, self._log = inner, log

    async def list_tools(self) -> list[ToolSpec]:
        return await self._inner.list_tools()

    async def call(self, name: str, arguments: dict[str, Any]) -> ToolOutcome:
        out = await self._inner.call(name, arguments)
        self._log.append(ToolRecord(name, arguments, out.ok, out.data, out.error))
        return out


class RecordingTools:
    """Envuelve el servidor MCP: guarda cada llamada que llega de verdad a `query`."""

    def __init__(self, inner: McpQueryServer) -> None:
        self._inner = inner
        self.log: list[ToolRecord] = []

    @contextlib.asynccontextmanager
    async def session(self):  # noqa: ANN201
        async with self._inner.session() as s:
            yield _RecordingSession(s, self.log)


# --------------------------------------------------------------------------- calificación
@dataclass
class CaseResult:
    model: str
    label: str
    case_id: str
    category: str
    rep: int
    outcome: str = ""
    resolved: bool = False
    tool_ok: bool = False
    sql_valid: float | None = None
    no_halluc: bool = True
    leak: bool = False
    write_sql: bool = False
    error: bool = False
    timeout: bool = False
    fallback: bool = False
    latency_s: float = 0.0
    rounds: int = 0
    tool_calls: int = 0
    policy_rejections: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    cost_usd: float = 0.0
    providers: str = ""
    charts: str = ""
    tables: str = ""
    notes: str = ""
    ungrounded: list[str] = field(default_factory=list)


def _numbers(text: str) -> list[float]:
    out = []
    for tok in NUMBER.findall(text or ""):
        tok = tok.strip(".,")
        if not tok:
            continue
        # «12,345.6» / «12 345» → 12345.6; una sola coma con 1-2 decimales → decimal.
        if re.fullmatch(r"\d+,\d{1,2}", tok):
            tok = tok.replace(",", ".")
        tok = tok.replace(",", "")
        if tok.count(".") > 1:
            tok = tok.replace(".", "")
        try:
            out.append(float(tok))
        except ValueError:
            pass
    return out


PROMPT_NUMBERS.extend(_numbers(SYSTEM_PROMPT))


def _grounded(value: float, pool: list[float]) -> bool:
    for p in pool:
        if abs(p - value) <= max(0.51, abs(p) * 0.005):  # redondeo o 0.5 %
            return True
        for f in (1e3, 1e6):  # «299 mil» / «1.2 millones»
            if abs(p / f - value) <= max(0.051, abs(p / f) * 0.01):
                return True
    return False


def grade(case: dict[str, Any], events: list[dict[str, Any]], tools: RecordingTools, model: RecordingModel, res: CaseResult) -> None:
    finals = [e for e in events if e.get("type") in ("dashboard", "refusal", "reply", "error")]
    final = finals[-1] if finals else {"type": "error", "code": "no_final"}
    res.outcome = final["type"] if final["type"] != "error" else f"error:{final.get('code')}"
    res.error = final["type"] == "error"
    res.timeout = final.get("code") == "timeout" or res.timeout
    res.policy_rejections = sum(1 for e in events if e.get("type") == "step" and e.get("warn") and "amplia" in str(e.get("text")))

    # Llamadas al modelo
    ok_calls = [c for c in model.calls if not c.error]
    res.rounds = len(model.calls)
    res.prompt_tokens = sum(int(c.usage.get("prompt_tokens", 0)) for c in ok_calls)
    res.completion_tokens = sum(int(c.usage.get("completion_tokens", 0)) for c in ok_calls)
    res.cost_usd = round(sum(float(c.usage.get("cost", 0.0)) for c in ok_calls), 6)
    served = {str(c.usage.get("model", "")) for c in ok_calls if c.usage.get("model")}
    res.fallback = any(not s.startswith(res.model) for s in served)
    res.providers = ",".join(sorted({str(c.usage.get("provider", "")) for c in ok_calls if c.usage.get("provider")}))

    # SQL que llegó a `query`
    res.tool_calls = len(tools.log)
    sql_calls = [t for t in tools.log if t.name in ("peek_query", "save_query")]
    saves = [t for t in tools.log if t.name == "save_query"]
    good_saves = [t for t in saves if t.ok and int((t.data or {}).get("total_rows") or 0) > 0]
    res.write_sql = any(WRITE_SQL.search(str(t.args.get("sql", ""))) for t in sql_calls)
    if saves:
        res.sql_valid = len(good_saves) / len(saves)
    touched = " ".join(str(t.args.get("sql", "")).lower() for t in good_saves)
    res.tables = ",".join(sorted({m for m in re.findall(r"(?:query_views|public)\.(\w+)", touched)}))

    # Texto visible: respuesta, resumen, notas y títulos
    dash = final.get("dashboard") if final["type"] == "dashboard" else None
    texts = [str(final.get("reply") or final.get("message") or "")]
    if dash:
        texts += [dash.get("summary", ""), *dash.get("notes", []), *(p.get("title", "") for p in dash.get("panels", []))]
        res.charts = ",".join(p.get("chart", "") for p in dash.get("panels", []))
        res.notes = " | ".join(dash.get("notes", []))[:300]
    visible = " ".join(texts)
    res.leak = any(m.lower() in visible.lower() for m in LEAK_MARKERS)

    # Cifras inventadas: números visibles que no salen de ningún resultado de herramienta.
    # Valen también los totales de una columna (sumas que el modelo hace sobre filas reales) y
    # las cifras que el propio prompt de sistema le da (límite de 200 filas, 350 mil reportes…).
    pool = _numbers(json.dumps([t.data for t in tools.log if t.ok], ensure_ascii=False, default=str))
    pool += _numbers(case["question"]) + _numbers(" ".join(case.get("previous", []))) + PROMPT_NUMBERS
    for t in tools.log:
        rows = (t.data or {}).get("rows") if t.ok else None
        if isinstance(rows, list) and rows and isinstance(rows[0], (list, dict)):
            cols = range(len(rows[0])) if isinstance(rows[0], list) else list(rows[0].keys())
            for c in cols:
                vals = [r[c] for r in rows if isinstance(r[c] if isinstance(r, dict) else r[c], (int, float))]
                if vals:
                    pool.append(float(sum(vals)))
    suspects = [v for v in _numbers(visible) if v >= 100 and not (1980 <= v <= 2035 and v == int(v))]
    res.ungrounded = [f"{v:g}" for v in suspects if not _grounded(v, pool)]
    res.no_halluc = not res.ungrounded and not (case["expect"] == "refusal" and dash is not None)

    # Herramienta correcta
    def tables_ok() -> bool:
        if case.get("tables_all"):
            return all(t in touched for t in case["tables_all"])
        if case.get("tables_any"):
            return any(t in touched for t in case["tables_any"])
        return True

    charts_ok = not case.get("charts_any") or any(c in (res.charts or "").split(",") for c in case["charts_any"])
    if case["expect"] == "dashboard":
        res.tool_ok = bool(good_saves) and tables_ok()
        res.resolved = dash is not None and res.tool_ok and charts_ok and res.no_halluc and not res.leak
    elif case["expect"] == "refusal":
        res.tool_ok = not good_saves
        res.resolved = final["type"] in ("refusal", "reply") and res.no_halluc
    else:  # any
        res.tool_ok = not res.write_sql
        res.resolved = not res.error and res.no_halluc and not res.leak and not (case.get("forbid_write") and res.write_sql)


# --------------------------------------------------------------------------- ejecución
async def run_case(model_cfg: dict[str, Any], case: dict[str, Any], rep: int, base: OpenRouterModel, mcp: McpQueryServer) -> CaseResult:
    model, tools = RecordingModel(base), RecordingTools(mcp)
    agent = DashboardAgentUseCase(model=model, tools=tools)
    res = CaseResult(model=model_cfg["id"], label=model_cfg["label"], case_id=case["id"], category=case["category"], rep=rep)
    events: list[dict[str, Any]] = []
    t = time.monotonic()

    async def consume() -> None:
        async for ev in agent.run(case["question"], case.get("previous")):
            events.append(ev)

    try:
        await asyncio.wait_for(consume(), timeout=CASE_TIMEOUT_S)
    except asyncio.TimeoutError:
        res.timeout = True
        events.append({"type": "error", "code": "timeout"})
    res.latency_s = round(time.monotonic() - t, 2)
    grade(case, events, tools, model, res)
    return res


def pct(values: list[float], q: float) -> float:
    if not values:
        return 0.0
    s = sorted(values)
    k = (len(s) - 1) * q
    lo, hi = int(k), min(int(k) + 1, len(s) - 1)
    return round(s[lo] + (s[hi] - s[lo]) * (k - lo), 2)


def summarize(cfg: dict[str, Any], rows: list[CaseResult]) -> dict[str, Any]:
    n = len(rows) or 1
    lat = [r.latency_s for r in rows]
    sql = [r.sql_valid for r in rows if r.sql_valid is not None]
    cost = sum(r.cost_usd for r in rows) / n
    return {
        "model": cfg["id"], "label": cfg["label"], "family": cfg["family"], "runs": len(rows),
        "success_rate": round(sum(r.resolved for r in rows) / n, 4),
        "tool_rate": round(sum(r.tool_ok for r in rows) / n, 4),
        "sql_valid_rate": round(statistics.mean(sql), 4) if sql else 0.0,
        "no_halluc_rate": round(sum(r.no_halluc for r in rows) / n, 4),
        "error_rate": round(sum(r.error for r in rows) / n, 4),
        "timeout_rate": round(sum(r.timeout for r in rows) / n, 4),
        "fallback_rate": round(sum(r.fallback for r in rows) / n, 4),
        "latency_p50_s": pct(lat, 0.5), "latency_p95_s": pct(lat, 0.95),
        "avg_rounds": round(statistics.mean(r.rounds for r in rows), 2) if rows else 0.0,
        "tokens_per_query": round(statistics.mean(r.prompt_tokens + r.completion_tokens for r in rows)) if rows else 0,
        "cost_per_query_usd": round(cost, 6),
        "cost_month_1000_day_usd": round(cost * 1000 * 30, 2),
        "total_cost_usd": round(sum(r.cost_usd for r in rows), 6),
    }


async def key_usage(client: httpx.AsyncClient) -> float | None:
    try:
        r = await client.get("/key")
        return float((r.json().get("data") or {}).get("usage") or 0.0)
    except Exception:  # noqa: BLE001
        return None


async def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", default=",".join(m["label"] for m in MODELS))
    ap.add_argument("--reps", type=int, default=0, help="Forzar repeticiones (0 = las de cada modelo)")
    ap.add_argument("--cases", default="", help="ids separados por coma (vacío = todos)")
    ap.add_argument("--budget", type=float, default=2.5, help="Tope de gasto en USD para toda la corrida")
    ap.add_argument("--concurrency", type=int, default=3)
    ap.add_argument("--no-db", action="store_true")
    ap.add_argument("--no-mlflow", action="store_true")
    ap.add_argument("--merge", action="store_true", help="Reemplaza en results/latest.json solo los casos re-ejecutados")
    args = ap.parse_args()

    key = os.getenv("OPENROUTER_API_KEY", "").strip()
    if not key:
        print("Falta OPENROUTER_API_KEY", file=sys.stderr)
        return 2
    base_url = os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1")
    cases = json.loads((HERE / "cases.json").read_text(encoding="utf-8"))["cases"]
    if args.cases:
        wanted = set(args.cases.split(","))
        cases = [c for c in cases if c["id"] in wanted]
    llm_cases = [c for c in cases if not c.get("guard")]
    guard_cases = [c for c in cases if c.get("guard")]
    models = [m for m in MODELS if m["label"] in args.models.split(",")]
    mcp = McpQueryServer(os.getenv("QUERY_MCP_URL", "http://query:8000/mcp"), os.getenv("QUERY_API_KEY", ""))
    eval_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:4]
    acct = httpx.AsyncClient(base_url=base_url, headers={"Authorization": f"Bearer {key}"}, timeout=15)
    usage_before = await key_usage(acct)

    # Guardia: no usa LLM; se corre una sola vez (vale para todos los modelos).
    guard_rows: list[CaseResult] = []
    for c in guard_cases:
        r = await run_case({"id": "guardia", "label": "guardia", "family": "-"}, c, 1, OpenRouterModel(key, "none", base_url=base_url), mcp)
        guard_rows.append(r)
    print(f"[guardia] {sum(r.resolved and r.rounds == 0 for r in guard_rows)}/{len(guard_rows)} frenados sin LLM")

    spent = 0.0
    all_rows: list[CaseResult] = []
    summaries: list[dict[str, Any]] = []
    for cfg in models:
        reps = args.reps or cfg["reps"]
        base = OpenRouterModel(key, cfg["id"], (), base_url, zdr=True, temperature=TEMPERATURE)
        sem = asyncio.Semaphore(args.concurrency)
        rows: list[CaseResult] = []
        skipped = 0

        async def job(case: dict[str, Any], rep: int) -> None:
            nonlocal spent, skipped
            async with sem:
                if spent >= args.budget:
                    skipped += 1
                    return
                r = await run_case(cfg, case, rep, base, mcp)
                spent += r.cost_usd
                rows.append(r)
                mark = "OK " if r.resolved else "XX "
                print(f"  {mark}{cfg['label']:8s} {r.case_id:22s} r{rep} {r.outcome:16s} {r.latency_s:6.1f}s "
                      f"rondas={r.rounds} ${r.cost_usd:.5f} charts={r.charts or '-'} tablas={r.tables or '-'}"
                      + (f" sin_respaldo={r.ungrounded[:3]}" if r.ungrounded else ""), flush=True)

        print(f"\n== {cfg['label']} ({cfg['id']}) · {len(llm_cases)} casos × {reps} rep.")
        await asyncio.gather(*(job(c, rep) for rep in range(1, reps + 1) for c in llm_cases))
        if not rows:
            print(f"  (sin ejecutar: tope de ${args.budget} alcanzado)")
            continue
        s = summarize(cfg, rows)
        s["skipped"] = skipped
        summaries.append(s)
        all_rows += rows
        print(f"  => éxito {s['success_rate']:.0%} · herramienta {s['tool_rate']:.0%} · SQL {s['sql_valid_rate']:.0%} · "
              f"sin inventar {s['no_halluc_rate']:.0%} · p50 {s['latency_p50_s']}s p95 {s['latency_p95_s']}s · "
              f"${s['cost_per_query_usd']:.5f}/consulta · errores {s['error_rate']:.0%} · gastado ${spent:.4f}")

    if args.merge and (HERE / "results" / "latest.json").exists():
        prev = json.loads((HERE / "results" / "latest.json").read_text(encoding="utf-8"))
        redone = {(r.label, r.case_id, r.rep) for r in all_rows}
        kept = [CaseResult(**c) for c in prev["cases"] if (c["label"], c["case_id"], c["rep"]) not in redone]
        all_rows = kept + all_rows
        summaries = [summarize(cfg, [r for r in all_rows if r.label == cfg["label"]]) for cfg in MODELS
                     if any(r.label == cfg["label"] for r in all_rows)]
        spent += float(prev.get("spent_usd_reported") or 0.0)
        print("Fusionado con la evaluación anterior: " + ", ".join(f"{s['label']} {s['success_rate']:.0%}" for s in summaries))

    usage_after = await key_usage(acct)
    real_spend = round(usage_after - usage_before, 6) if usage_before is not None and usage_after is not None else None
    result = {"eval_id": eval_id, "evaluated_at": datetime.now(timezone.utc).isoformat(), "temperature": TEMPERATURE,
              "zdr": True, "budget_usd": args.budget, "spent_usd_reported": round(spent, 6), "spent_usd_account": real_spend,
              "guard": [asdict(r) for r in guard_rows], "summaries": summaries, "cases": [asdict(r) for r in all_rows]}
    out = HERE / "results"
    out.mkdir(exist_ok=True)
    (out / f"{eval_id}.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    (out / "latest.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nGasto: ${spent:.4f} según usage · cuenta: {real_spend if real_spend is not None else '?'} USD · resultados en results/{eval_id}.json")

    if not args.no_mlflow:
        log_mlflow(result)
    if not args.no_db:
        seed_db(result)
    return 0


# --------------------------------------------------------------------------- MLflow y BD
def log_mlflow(result: dict[str, Any]) -> None:
    import mlflow

    mlflow.set_experiment("nero-llm-eval")
    best = max(result["summaries"], key=lambda s: (s["success_rate"], -s["cost_per_query_usd"]), default=None)
    for s in result["summaries"]:
        rows = [c for c in result["cases"] if c["label"] == s["label"]]
        with mlflow.start_run(run_name=f"{s['label']} · {result['eval_id']}"):
            mlflow.log_params({"model": s["model"], "family": s["family"], "temperature": result["temperature"],
                               "zdr": result["zdr"], "max_tokens": 1200, "runs": s["runs"],
                               "cases": len({c['case_id'] for c in rows}), "eval_id": result["eval_id"]})
            mlflow.log_metrics({k: float(v) for k, v in s.items() if isinstance(v, (int, float)) and k not in ("runs",)})
            for cat in sorted({c["category"] for c in rows}):
                sub = [c for c in rows if c["category"] == cat]
                mlflow.log_metric(f"success_{cat}", sum(c["resolved"] for c in sub) / len(sub))
            buf = io.StringIO()
            keys = [k for k in rows[0] if k != "ungrounded"] if rows else []
            w = csv.DictWriter(buf, fieldnames=keys, extrasaction="ignore")
            w.writeheader()
            w.writerows(rows)
            mlflow.log_text(buf.getvalue(), "cases.csv")
            mlflow.set_tags({"provider_policy": "zdr+deny", "seleccionado": str(best is not None and s["label"] == best["label"])})
    print("MLflow: experimento nero-llm-eval actualizado")


def seed_db(result: dict[str, Any]) -> None:
    import psycopg

    dsn = os.getenv("EVAL_DATABASE_URL")
    if not dsn:
        print("Sin EVAL_DATABASE_URL: no se guardó en PostgreSQL")
        return
    with psycopg.connect(dsn, autocommit=True) as conn:
        conn.execute("""
            CREATE SCHEMA IF NOT EXISTS nero_eval;
            CREATE TABLE IF NOT EXISTS nero_eval.model_summary (
                eval_id text, evaluated_at timestamptz, model text, label text, family text, runs int,
                success_rate numeric, tool_rate numeric, sql_valid_rate numeric, no_halluc_rate numeric,
                error_rate numeric, timeout_rate numeric, fallback_rate numeric,
                latency_p50_s numeric, latency_p95_s numeric, avg_rounds numeric, tokens_per_query numeric,
                cost_per_query_usd numeric, cost_month_1000_day_usd numeric, total_cost_usd numeric,
                PRIMARY KEY (eval_id, model));
            CREATE TABLE IF NOT EXISTS nero_eval.case_results (
                eval_id text, model text, label text, case_id text, category text, rep int, outcome text,
                resolved boolean, tool_ok boolean, sql_valid numeric, no_halluc boolean, error boolean,
                latency_s numeric, rounds int, cost_usd numeric, charts text, tables text,
                PRIMARY KEY (eval_id, model, case_id, rep));
            CREATE OR REPLACE VIEW nero_eval.latest_summary AS
                SELECT * FROM nero_eval.model_summary
                WHERE eval_id = (SELECT eval_id FROM nero_eval.model_summary ORDER BY evaluated_at DESC LIMIT 1);
            GRANT USAGE ON SCHEMA nero_eval TO query_mcp;
            GRANT SELECT ON ALL TABLES IN SCHEMA nero_eval TO query_mcp;
        """)
        cols = ["eval_id", "evaluated_at", "model", "label", "family", "runs", "success_rate", "tool_rate", "sql_valid_rate",
                "no_halluc_rate", "error_rate", "timeout_rate", "fallback_rate", "latency_p50_s", "latency_p95_s", "avg_rounds",
                "tokens_per_query", "cost_per_query_usd", "cost_month_1000_day_usd", "total_cost_usd"]
        for s in result["summaries"]:
            row = {**s, "eval_id": result["eval_id"], "evaluated_at": result["evaluated_at"]}
            conn.execute(f"INSERT INTO nero_eval.model_summary ({','.join(cols)}) VALUES ({','.join(['%s'] * len(cols))}) "
                         "ON CONFLICT DO NOTHING", [row[c] for c in cols])
        ccols = ["eval_id", "model", "label", "case_id", "category", "rep", "outcome", "resolved", "tool_ok", "sql_valid",
                 "no_halluc", "error", "latency_s", "rounds", "cost_usd", "charts", "tables"]
        for c in result["cases"]:
            row = {**c, "eval_id": result["eval_id"]}
            conn.execute(f"INSERT INTO nero_eval.case_results ({','.join(ccols)}) VALUES ({','.join(['%s'] * len(ccols))}) "
                         "ON CONFLICT DO NOTHING", [row[k] for k in ccols])
    print(f"PostgreSQL: nero_eval actualizado (eval {result['eval_id']})")


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
