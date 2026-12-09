"""Rutas HTTP del agente (sin red: el modelo queda deshabilitado sin llave)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
os.environ["OPENROUTER_API_KEY"] = ""

from fastapi.testclient import TestClient  # noqa: E402

from adi.presentation.app import create_app  # noqa: E402
from adi.presentation.client_key import CLIENT_KEY  # noqa: E402

client = TestClient(create_app(), headers={"X-Nero-Key": CLIENT_KEY})
anon = TestClient(create_app())


def events(resp):
    import json
    return [json.loads(l[5:]) for l in resp.text.splitlines() if l.startswith("data:")]


class RouteTests(unittest.TestCase):
    def test_health(self):
        r = client.get("/api/health")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["agent"], "Nero")

    def test_rechazo_por_stream(self):
        r = client.post("/api/agent", json={"message": "escribe fibonacci en python"})
        evs = events(r)
        self.assertEqual(evs[0]["type"], "refusal")
        self.assertEqual(evs[-1]["type"], "done")

    def test_sin_llave_avisa(self):
        evs = events(client.post("/api/agent", json={"message": "nacimientos por departamento"}))
        self.assertEqual(evs[0]["code"], "llm_disabled")

    def test_query_id_invalido(self):
        self.assertEqual(client.get("/api/queries/../../etc/rows").status_code, 404)
        self.assertEqual(client.get("/api/queries/x;drop/rows").status_code, 422)

    def test_filas_solo_una_pagina_pequena(self):
        self.assertEqual(client.get("/api/queries/abcdef12-3456/rows?page=2").status_code, 422)
        self.assertEqual(client.get("/api/queries/abcdef12-3456/rows?page_size=1000").status_code, 422)

    def test_presets_lista(self):
        ids = [p["id"] for p in client.get("/api/dashboards/presets").json()["presets"]]
        self.assertIn("vitales", ids)

    def test_endpoints_viejos_eliminados(self):
        self.assertEqual(client.post("/api/chat", json={"message": "x"}).status_code, 404)


if __name__ == "__main__":
    unittest.main()

    def test_sin_llave_de_cliente_es_tetera(self):
        self.assertEqual(anon.get("/api/health").status_code, 200)
        self.assertEqual(anon.get("/api/catalog").status_code, 418)
        self.assertEqual(anon.post("/api/agent", json={"message": "hola"}).status_code, 418)
        bad = TestClient(create_app(), headers={"X-Nero-Key": "x" * 128})
        self.assertEqual(bad.get("/api/dashboards/presets").status_code, 418)
