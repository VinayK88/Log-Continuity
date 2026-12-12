import json
import unittest
from pathlib import Path

from forecast import evaluate, predict, sigmoid, split, synthetic, vector


class ForecastTests(unittest.TestCase):
    def setUp(self):
        self.rows = synthetic()

    def test_no_label_overlap(self):
        train, test, cutoff = split(self.rows)
        self.assertLess(max(r["known"] for r in train), cutoff.isoformat())
        self.assertEqual(min(r["observed"] for r in test), cutoff.isoformat())

    def test_holdout_cannot_change_fit(self):
        first = evaluate(self.rows)
        for r in self.rows[-120:]:
            r["y"] = 1-r["y"]
        self.assertEqual(first["model"], evaluate(self.rows)["model"])

    def test_results_match_card(self):
        result = evaluate(self.rows[::-1])
        published = json.loads(Path(__file__).with_name("evaluation.json").read_text())
        for k in ("base_brier", "model_brier", "tested", "trained", "positives_found"):
            self.assertEqual(result[k], published[k])
        self.assertEqual(sum(b["count"] for b in result["calibration"]), result["tested"])

    def test_explanation_reconstructs_estimate(self):
        model = evaluate(self.rows)["model"]
        out = predict(model, self.rows[-1]["x"])
        score = sigmoid(out["log_odds_intercept"]+sum(out["log_odds_terms"].values()))
        self.assertAlmostEqual(score, out["probability"])

    def test_invalid_feature(self):
        x = self.rows[0]["x"]
        x[next(iter(x))] = float("nan")
        with self.assertRaises(ValueError):
            vector(x)

    def test_duplicate(self):
        with self.assertRaises(ValueError):
            split(self.rows + self.rows[:1])

    def test_maturity(self):
        self.rows[0]["known"] = "2000-01-01"
        with self.assertRaises(ValueError):
            split(self.rows)
