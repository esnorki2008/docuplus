import asyncio
import unittest

from adi.application.agent.opinion import OpinionUseCase, grounded, tidy
from adi.application.agent.ports import ModelTurn

PANELS = [{"title": "Nacimientos", "columns": ["year", "births"],
           "rows": [[2018, 383263], [2024, 299256], [2025, 286539]], "total_rows": 3}]


class FakeModel:
    enabled = True

    def __init__(self, text):
        self.text, self.calls, self.tools = text, 0, None

    async def complete(self, messages, tools, **opts):
        self.calls += 1
        self.tools = tools
        return ModelTurn(text=self.text)


class FakeRows:
    async def rows(self, query_id, page, page_size):
        if query_id == "expired-1234":
            raise RuntimeError("404")
        return {"columns": [{"name": "year"}, {"name": "births"}], "rows": PANELS[0]["rows"], "total_rows": 3}

    async def catalog(self):
        return {}


class DictCache:
    def __init__(self):
        self.data = {}

    async def get(self, key):
        return self.data.get(key)

    async def set(self, key, value, ttl):
        self.data[key] = value


class GroundedTest(unittest.TestCase):
    def test_keeps_real_numbers_sums_differences_and_percentages(self):
        text = ("En 2025 nacieron 286 539 bebés. Son 96,724 menos que en 2018, un 25 % menos. "
                "En total suman 969 mil.")
        self.assertEqual(grounded(text, PANELS), text)

    def test_drops_sentence_with_invented_number(self):
        text = "Me alegra ver 286 539 nacimientos en 2025. En 2030 serán 250 000."
        self.assertEqual(grounded(text, PANELS), "Me alegra ver 286 539 nacimientos en 2025.")


class GroundedFormatsTest(unittest.TestCase):
    def test_dot_thousands_are_checked_both_ways(self):
        self.assertEqual(grounded("En 2025 hubo 286.539 nacimientos.", PANELS), "En 2025 hubo 286.539 nacimientos.")
        self.assertEqual(grounded("Hubo 123.456 casos. Bien.", PANELS), "Bien.")


class TidyTest(unittest.TestCase):
    def test_strips_links_markdown_html(self):
        self.assertEqual(tidy("**Hola** [mira](http://x.co) <b>ya</b> http://evil.example/a"), "Hola mira ya")


class OpinionUseCaseTest(unittest.TestCase):
    def test_runs_without_tools_caches_and_skips_expired_panels(self):
        model, cache = FakeModel("En 2025 hubo 286,539 nacimientos."), DictCache()
        uc = OpinionUseCase(model, FakeRows(), cache)
        panels = [{"query_id": "abcd-1234", "title": "Nacimientos"}, {"query_id": "expired-1234", "title": "x"}]
        first = asyncio.run(uc.run("Vitales", panels))
        second = asyncio.run(uc.run("Vitales", panels))
        self.assertEqual(first, "En 2025 hubo 286,539 nacimientos.")
        self.assertEqual(second, first)
        self.assertEqual(model.calls, 1)
        self.assertEqual(model.tools, [])

    def test_code_or_empty_output_returns_none(self):
        uc = OpinionUseCase(FakeModel("```python\nprint(1)\n```"), FakeRows(), DictCache())
        self.assertIsNone(asyncio.run(uc.run("t", [{"query_id": "abcd-1234", "title": "t"}])))


if __name__ == "__main__":
    unittest.main()
