"""Optional dependencies required. Run with python -m unittest api_checks."""
import json
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi.testclient import TestClient

from forecast import synthetic
from service import app, example


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.db = Path(folder.name)/"runs.db"
        self.key = "local-test-fixture-123456789"
        env = patch.dict(os.environ, REVIEW_KEY=self.key, DATABASE_URL="", REVIEW_DB=str(self.db))
        env.start()
        self.addCleanup(env.stop)
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        self.client.headers["X-API-Key"] = self.key

    def test_contract(self):
        body = self.client.get("/v1/example").json()
        expected = json.loads(Path(__file__).with_name("case-result.json").read_text())
        response = self.client.post("/v1/analyze", json=body)
        self.assertEqual(response.status_code, 200, response.text)
        for k in ("metrics", "evidence"):
            self.assertEqual(response.json()[k], expected[k])

    def test_repeat_import(self):
        for _ in range(2):
            self.client.post("/v1/analyze", json=example()).raise_for_status()
        results = self.client.get("/v1/history").json()
        self.assertEqual(len(results), 1)
        self.assertEqual(set(results[0]), {"run_id", "metrics", "created"})

    def test_missing_key(self):
        del self.client.headers["X-API-Key"]
        self.assertEqual(self.client.get("/v1/history").status_code, 401)
        self.assertEqual(self.client.post("/v1/analyze", json=example()).status_code, 401)
        self.assertFalse(self.db.exists())

    def test_unconfigured(self):
        os.environ.pop("REVIEW_KEY")
        self.assertEqual(self.client.get("/v1/history").status_code, 503)

    def test_safe_errors(self):
        data = example()
        data["policy"]["as_of"] = "private-reference"
        r = self.client.post("/v1/analyze", json=data)
        self.assertEqual(r.status_code, 422)
        self.assertNotIn("private-reference", r.text)
        self.assertFalse(self.db.exists())

    def test_extra_fields(self):
        r = self.client.post("/v1/analyze", json={**example(), "extra": "private-reference"})
        self.assertEqual(r.status_code, 422)
        self.assertNotIn("private-reference", r.text)

    def test_model(self):
        history = synthetic()
        r = self.client.post("/v1/forecast", json={"history": history, "candidate": history[-1]["x"]})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()["evaluation"]["tested"], 120)
        self.assertTrue(0 <= r.json()["candidate"]["probability"] <= 1)

    def test_demo(self):
        self.assertIn("Scenario explorer", self.client.get("/demo").text)
        self.assertIn("/v1/analyze", self.client.get("/openapi.json").json()["paths"])

    def test_summary_comparison(self):
        data = example()
        self.assertEqual(self.client.get("/v1/changes").status_code, 409)
        first = self.client.post("/v1/analyze", json=data).json()
        data["policy"]["as_of"] = "2026-12-01T12:05:00Z"
        second = self.client.post("/v1/analyze", json=data).json()
        result = self.client.get("/v1/changes").json()
        self.assertEqual(result["older"], first["run_id"])
        self.assertEqual(result["newer"], second["run_id"])
        self.assertEqual(set(result["changes"]), set(first["metrics"]))

    def test_model_card(self):
        self.assertTrue(self.client.get("/v1/model").json()["synthetic"])
        self.assertEqual(self.client.get("/health").json()["status"], "up")

    def test_forecast_rejects_wrong_features(self):
        payload = {"history": synthetic(), "candidate": dict(a=1, b=2, c=3, d=4)}
        self.assertEqual(self.client.post("/v1/forecast", json=payload).status_code, 422)
