from decimal import Decimal
import unittest

from examples.cost_study.analyze import compare_usage, estimated_cost, summarize
from examples.cost_study.measure import measure


class CostStudyTests(unittest.TestCase):
    def test_cost_uses_uncached_and_cached_separately(self):
        usage = {"uncached_input_tokens": 100, "cached_input_tokens": 800, "output_tokens": 100}
        self.assertEqual(estimated_cost(usage, tuple(map(Decimal, ("2", "0.5", "8")))), Decimal("0.0014"))

    def test_comparison_normalizes_run_counts(self):
        a = dict(valid=1, input_tokens=80, cached_input_tokens=60, uncached_input_tokens=20,
                 output_tokens=10, seconds=2)
        b = {k: v * 2 for k, v in a.items()}
        self.assertEqual(compare_usage(a, b)["input_tokens"]["fraction_change"], 0)
        self.assertIsNone(compare_usage({**a, "valid": 0}, b))

    def test_measurement_labels_root_savings(self):
        from unittest.mock import patch
        from pathlib import Path
        with patch("examples.cost_study.measure.case_path", return_value=Path("original")), \
             patch("examples.cost_study.measure.guide", return_value=Path("compact")), \
             patch.object(Path, "read_text", side_effect=["aaaa", "aa", "bbbb", "bb"]):
            result = measure(list)
        self.assertEqual(result["sdk"]["saved_tokens"], 2)

    def test_missing_runs_are_excluded(self):
        def row(variant, passed):
            return {"finished": True, "grade": {"returncode": 0 if passed else 1, "pass": passed},
                    "instruction_sha256": "same", "usage": {"input_tokens": 100, "cached_input_tokens": 80,
                                                            "output_tokens": 10}, "seconds": 2, "events": []}
        rows = {("x", 0, v): row(v, v != "compact") for v in ("baseline", "aa", "compact")}
        summary = summarize(rows, 2)
        self.assertEqual(summary["totals"]["compact"]["uncached_input_tokens"], 20)
        self.assertEqual(summary["cases"]["x"]["paired"]["compact"]["loss"], 1)
        self.assertEqual(summary["totals"]["compact"]["missing_or_infra"], 1)
