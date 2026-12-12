import unittest
from xml.etree import ElementTree

import studio
from figure import poster


class ScenarioTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = studio.sample()
        cls.runs = studio.build(cls.data, studio.NOW, True)["runs"]

    def test_direction(self):
        scores = [r["score"] for r in self.runs]
        self.assertEqual(scores, sorted(scores, reverse=True))
        self.assertNotEqual(scores[0], scores[-1])

    def test_cohort_stable(self):
        for run in self.runs:
            self.assertEqual(len(run["rows"]), 8)
            self.assertEqual(len(run["metrics"]), 4)
            ElementTree.fromstring(run["svg"])

    def test_dataset_replay(self):
        self.assertEqual(self.data, studio.sample())
        self.assertEqual([r["score"] for r in self.runs],
                         [r["score"] for r in studio.scenarios(self.data[::-1], studio.NOW)])

    def test_readme_figure(self):
        picture = poster()
        ElementTree.fromstring(picture)
        self.assertEqual(picture, (studio.ROOT / "scenario.svg").read_text().strip())

    def test_embedded_payload(self):
        value = "</script><script>alert(1)</script>"
        self.assertNotIn(value, studio.render({"label": value}))

    def test_small_export(self):
        small = studio.load(studio.ROOT / "sample.csv")
        runs = studio.build(small, studio.NOW)["runs"]
        self.assertEqual(len(runs), 5)
        self.assertTrue(all(r["rows"] for r in runs))

    def test_policy_edge(self):
        rows = [dict(source="A", cadence_minutes="5", heartbeat="2026-12-01T11:53Z")]
        rows += rows
        runs = studio.scenarios(rows, studio.NOW)
        self.assertEqual(runs[0]["score"], 2)
        self.assertEqual(runs[2]["score"], 0)
