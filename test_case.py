import json
import unittest

from case_study import ROOT, evaluate_fixture


class CaseTest(unittest.TestCase):
    def test_decision(self):
        policy = json.loads((ROOT / "case.json").read_text())
        result = evaluate_fixture(policy)
        rows = result["evidence"]
        self.assertEqual(result["metrics"]["Missed slots"], 6)
        self.assertEqual(result["metrics"]["Open gaps"], 1)
        self.assertEqual(next(x for x in rows if x["ongoing"])["source"], "Identity")
