"""Run against a local API with default development CORS settings."""
import json
import unittest
from urllib.request import Request, urlopen


class HealthTests(unittest.TestCase):
    def test_local_dashboard(self):
        origin = "http://localhost:5173"
        request = Request("http://127.0.0.1:8000/health", headers={"Origin": origin})
        with urlopen(request, timeout=5) as response:
            self.assertEqual(response.status, 200)
            self.assertEqual(response.headers["Access-Control-Allow-Origin"], origin)
            self.assertEqual(json.load(response), {"service": "carespace", "status": "ok"})

    def test_unknown_origin_has_no_cors_grant(self):
        request = Request(
            "http://127.0.0.1:8000/health", headers={"Origin": "https://unknown.invalid"}
        )
        with urlopen(request, timeout=5) as response:
            self.assertNotIn("Access-Control-Allow-Origin", response.headers)
