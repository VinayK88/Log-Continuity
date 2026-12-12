import unittest
import json
from pathlib import Path

import analysis_engine as engine
from benchmark import report, run
from studio import NOW


class BenchmarkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = run(dict(as_of=NOW.isoformat(), **engine.demo()))

    def test_published_results(self):
        fixture = Path(__file__).with_name("metrics.json")
        self.assertEqual(self.result["metrics"], json.loads(fixture.read_text()))

    def test_report_escaping(self):
        page = report({"metrics": {}, "evidence": [{"test": "<svg onload=bad>"}]}, "Demo")
        self.assertNotIn("<svg onload", page)

    def test_duplicate(self):
        data = engine.demo()
        data["intervals"].append(data["intervals"][0])
        with self.assertRaises(ValueError):
            engine.evaluate(data, NOW)

    def test_holdout_isolation(self):
        data = engine.demo()
        data["intervals"][500]["interval_sec"] = 9000
        out = engine.evaluate(data, NOW)
        self.assertEqual(out["evidence"][1]["grace_sec"], self.result["evidence"][1]["grace_sec"])

    def test_at_deadline(self):
        data = engine.demo()
        data.update(warmup=1, intervals=data["intervals"][:2])
        data["intervals"][1]["interval_sec"] = 420
        self.assertEqual(engine.evaluate(data, NOW)["scores"]["fixed"]["fp"], 0)

    def test_accounting(self):
        for item in self.result["scores"].values():
            self.assertEqual(item["tp"]+item["fn"], 215)
