import unittest
from pathlib import Path

from log_continuity import analyze, instant, load


class TestReport(unittest.TestCase):
    def setUp(self):
        self.rows = load(Path(__file__).with_name("sample.csv"))
        self.now = instant("2026-12-01T12:00Z")

    def test_sample(self):
        out = analyze(self.rows, self.now)
        self.assertEqual(len(out["findings"]), 3)
        self.assertEqual(out["duplicates"], 1)
        self.assertEqual([x["missed_slots"] for x in out["findings"]], [1, 2, 3])
        self.assertFalse(out["findings"][1]["ongoing"])

    def test_invalid_export(self):
        rows = self.rows
        rows[1]["cadence_minutes"] = "5"
        with self.assertRaises(ValueError):
            analyze(rows, self.now)

    def test_offset_equivalence(self):
        other = instant("2026-12-01T07:00-05:00")
        self.assertEqual(analyze(self.rows, self.now), analyze(self.rows, other))

    def test_clean_case(self):
        self.assertEqual(analyze([self.rows[4]], self.now)["findings"], [])
