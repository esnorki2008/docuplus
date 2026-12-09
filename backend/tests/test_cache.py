import asyncio
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from adi.application.agent.cache import CachedDashboardAgent, cache_key  # noqa: E402
from adi.infrastructure.cache.memcached import MemcachedResponseCache  # noqa: E402


class FakeCache:
    def __init__(self):
        self.data, self.sets = {}, 0

    async def get(self, key):
        return self.data.get(key)

    async def set(self, key, value, ttl):
        self.sets += 1
        self.data[key] = value


class FakeAgent:
    def __init__(self, events):
        self.events, self.calls = events, 0

    async def run(self, message, previous=None):
        self.calls += 1
        for e in self.events:
            yield e


def collect(agent, msg, prev=None):
    async def go():
        return [e async for e in agent.run(msg, prev)]
    return asyncio.run(go())


DASH = [{"type": "step", "tool": "start", "text": "x"}, {"type": "dashboard", "dashboard": {"title": "T"}, "reply": "ok"}]


class CacheTests(unittest.TestCase):
    def test_misma_solicitud_no_llama_al_llm(self):
        inner, cache = FakeAgent(DASH), FakeCache()
        agent = CachedDashboardAgent(inner, cache, 60)
        collect(agent, "Gasolina por día")
        second = collect(agent, "  Gasolina por día ")
        self.assertEqual(inner.calls, 1)
        self.assertEqual(second[0]["tool"], "cache")
        self.assertEqual(second[-1]["type"], "dashboard")
        self.assertTrue(second[-1]["cached"])

    def test_distinta_solicitud_o_contexto_si_llama(self):
        inner = FakeAgent(DASH)
        agent = CachedDashboardAgent(inner, FakeCache(), 60)
        collect(agent, "Gasolina por día")
        collect(agent, "gasolina por día")  # exacta: mayúsculas cuentan
        collect(agent, "Gasolina por día", ["antes"])
        self.assertEqual(inner.calls, 3)
        self.assertNotEqual(cache_key("a", None), cache_key("a", ["b"]))

    def test_errores_y_rechazos_no_se_guardan(self):
        cache = FakeCache()
        for ev in ({"type": "error", "code": "timeout", "message": "x"}, {"type": "refusal", "reason": "r", "message": "no hay datos"}):
            collect(CachedDashboardAgent(FakeAgent([ev]), cache, 60), "algo")
        self.assertEqual(cache.sets, 0)

    def test_memcached_caido_no_rompe(self):
        cache = MemcachedResponseCache("127.0.0.1:1")  # nadie escucha
        self.assertIsNone(asyncio.run(cache.get("k")))
        asyncio.run(cache.set("k", [1], 10))


if __name__ == "__main__":
    unittest.main()
