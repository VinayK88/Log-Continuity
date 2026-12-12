"""Exercise policy boundaries, rendering and the public CLI."""

import json
from pathlib import Path
import subprocess
import sys
import unittest
from xml.etree import ElementTree

from log_continuity import analyze, enrich, instant, load
import visuals

ROOT = Path(__file__).resolve().parent


def cli(*args):
    return subprocess.run([sys.executable, str(ROOT / "log_continuity.py"), *args],
                          cwd=ROOT, capture_output=True, text=True)


class ReportTests(unittest.TestCase):
    def setUp(self):
        self.rows = load(ROOT / "sample.csv")
        self.now = instant("2026-12-01T12:00Z")

    def test_evidence(self):
        out = analyze(self.rows, self.now)
        enrich(self.rows, self.now, out)
        items = out["findings"]
        self.assertEqual(out["coverage"]["identity"]["receipt_pct"], 28.57)
        self.assertEqual(out["coverage"]["identity"]["outstanding"], 3)
        self.assertEqual(out["coverage"]["endpoint"]["missed"], 0)

    def test_boundary(self):
        rows = self.rows
        rows[-1]["heartbeat"] = "2026-12-01T11:45:01Z"
        self.assertEqual(len(analyze(rows, self.now)["findings"]), 2)

    def test_preview_matches_sample(self):
        run = cli("--format", "svg")
        self.assertEqual(run.returncode, 0, run.stderr)
        ElementTree.fromstring(run.stdout)
        self.assertEqual(run.stdout, (ROOT / "preview.svg").read_text(encoding="utf-8"))

    def test_escape_untrusted_label(self):
        value = "<script>bad</script>"
        graphic = visuals.svg(([], [(value, 1)], 1), self.now)
        ElementTree.fromstring(graphic)
        self.assertNotIn("<script>", graphic)
        data = {"findings": [{visuals.KEY: value, "decision": value}]}
        page = visuals.html(data, graphic)
        self.assertNotIn(value, page)
        self.assertIn("&lt;script&gt;", page)

    def test_exit_codes(self):
        run = cli("--fail-on-findings")
        self.assertEqual(run.returncode, 1)
        self.assertTrue(json.loads(run.stdout)["findings"])
        self.assertEqual(cli("sample.csv").returncode, 2)

    def test_clean_report(self):
        graphic = visuals.svg(([], [], 0), self.now)
        self.assertIn("No items", graphic)
        self.assertIn("Full summary", visuals.html({"findings": []}, graphic))

    def test_reject_naive_time(self):
        with self.assertRaises(ValueError):
            instant("2026-12-01T00:00")
