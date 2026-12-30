import unittest

from examples.full_study.analyze import summarize, verdict
from examples.full_study.build import reordered


class FullStudyTests(unittest.TestCase):
    def test_reorder_preserves_sections_and_fences(self):
        original = "# Guide\nIntro\n## One\n```\n## code\n```\n## Two\nRule\n"
        result = reordered(original)
        self.assertLess(result.index("## Two"), result.index("## One"))
        self.assertIn("```\n## code\n```", result)

    def test_incomplete_and_control_mismatch(self):
        def row(variant, passed, digest="same", finished=True):
            return {"case": "x", "trial": 0, "variant": variant, "finished": finished,
                    "grade": {"pass": passed, "returncode": 0 if passed else 1},
                    "instruction_sha256": digest, "seconds": 1, "usage": {}}
        rows = [row("baseline", True), row("aa", True), row("reordered", False), row("expanded", False, finished=False)]
        summary = summarize(rows, 1)["x"]
        self.assertEqual(summary["paired"]["reordered"]["loss"], 1)
        self.assertEqual(summary["paired"]["expanded"]["inconclusive"], 1)
        rows[1]["instruction_sha256"] = "different"
        with self.assertRaises(ValueError):
            summarize(rows, 1)

    def test_verdict_requires_stable_control(self):
        self.assertEqual(verdict({"loss": 2}), "repeated_loss_signal")
        self.assertEqual(verdict({"loss": 2, "control_disagreement": 1}), "review")
        self.assertEqual(verdict({"both_fail": 3}), "baseline_uninformative")
