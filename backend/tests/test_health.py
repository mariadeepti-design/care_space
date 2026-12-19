import unittest

from fastapi.testclient import TestClient

from app.main import app


class HealthTests(unittest.TestCase):
    client = TestClient(app)

    def test_local_dashboard(self):
        origin = "http://localhost:5173"
        response = self.client.get("/health", headers={"Origin": origin})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["Access-Control-Allow-Origin"], origin)
        self.assertEqual(response.json(), {"service": "carespace", "status": "ok"})

    def test_unknown_origin_has_no_cors_grant(self):
        response = self.client.get(
            "/health", headers={"Origin": "https://unknown.invalid"}
        )
        self.assertNotIn("Access-Control-Allow-Origin", response.headers)
