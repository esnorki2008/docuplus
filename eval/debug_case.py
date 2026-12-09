"""Depura una pregunta: imprime cada evento, llamada a herramienta y respuesta del modelo."""
import asyncio, json, os, sys
from run_eval import RecordingModel, RecordingTools
from adi.application.agent.use_cases import DashboardAgentUseCase
from adi.infrastructure.llm.openrouter import OpenRouterModel
from adi.infrastructure.mcp.query_client import McpQueryServer

async def main(q: str, model_id: str) -> None:
    m = RecordingModel(OpenRouterModel(os.environ["OPENROUTER_API_KEY"], model_id, (), zdr=True))
    t = RecordingTools(McpQueryServer(os.environ["QUERY_MCP_URL"], os.getenv("QUERY_API_KEY", "")))
    async for ev in DashboardAgentUseCase(model=m, tools=t).run(q):
        print("EVENT", json.dumps(ev, ensure_ascii=False)[:400])
    for c in t.log:
        print("TOOL", c.name, json.dumps(c.args, ensure_ascii=False)[:300], "ok" if c.ok else c.error[:200])
    print("COST", sum(float(c.usage.get("cost", 0)) for c in m.calls))

asyncio.run(main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "z-ai/glm-5.3-flash"))
