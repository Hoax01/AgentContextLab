import contextlib
from decimal import Decimal
import io
import json
from pathlib import Path
import tempfile
import unittest

from agentlab.cli import deduplicate, inspect_guides, main, render_report, save_summary, tradeoffs


class CliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def report(self):
        rows = []
        for variant in ("baseline", "aa", "candidate"):
            for trial in range(2):
                trace = f"{variant}-{trial}.json"
                self.write(trace, json.dumps({"usage": {"input_tokens": 100, "cached_input_tokens": 60,
                                                       "output_tokens": 10}}))
                rows.append(dict(task="task", trial=trial, variant=variant, pass_=True,
                                 stop="finish", seconds=1, trace=trace))
        for row in rows:
            row["pass"] = row.pop("pass_")
        data = {"status": "complete", "instruction_sha256": {"baseline": "same", "aa": "same", "candidate": "new"},
                "tasks": [{"id": "task"}], "config": {"trials": 2}, "rows": rows}
        return self.write("report.json", json.dumps(data))

    def test_deduplication_preserves_sections_lists_and_code(self):
        text = "# A\n\nRepeat me.\n\nRepeat me.\n\n- item\n\n- item\n\n```\nRepeat me.\n```\n\n# B\n\nRepeat me.\n"
        result, count = deduplicate(text)
        self.assertEqual(count, 1)
        self.assertEqual(result.count("Repeat me."), 3)
        self.assertEqual(result.count("- item"), 2)

    def test_suggest_never_overwrites(self):
        original = self.write("old.md", "Hello.\n\nHello.\n")
        output = self.root / "new.md"
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(main(["suggest", str(original), "--output", str(output)]), 0)
        self.assertEqual(original.read_text(), "Hello.\n\nHello.\n")
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            main(["suggest", str(original), "--output", str(output)])

    def test_inspect_and_diff(self):
        a, b = self.write("a.md", "one\n"), self.write("b.md", "one two\n")
        result = inspect_guides(a, b)
        self.assertEqual(result["byte_change"], 4)
        self.assertIn("+one two", result["diff"])

    def test_tradeoffs_and_supplied_rates(self):
        report = self.report()
        result = tradeoffs(report, [Decimal("2"), Decimal("1"), Decimal("4")])
        row = result["variants"]["baseline"]
        self.assertEqual(row["uncached_input_tokens"], 80)
        self.assertEqual(Decimal(row["estimated_cost"]), Decimal("0.00036"))
        self.assertEqual(result["detector"]["verdict"], "no_regression_observed")
        self.assertIn("Uncached", render_report(result))
        save_summary(report, self.root / "summary")
        with self.assertRaises(FileExistsError):
            save_summary(report, self.root / "summary")

    def test_missing_usage_is_unknown_and_paths_are_confined(self):
        report = self.report()
        (self.root / "baseline-0.json").unlink()
        self.assertIsNone(tradeoffs(report)["variants"]["baseline"]["uncached_input_tokens"])
        data = json.loads(report.read_text())
        data["rows"][0]["trace"] = "../outside.json"
        report.write_text(json.dumps(data))
        with self.assertRaises(ValueError):
            tradeoffs(report)

    def test_local_trace_usage_and_invalid_rates(self):
        from agentlab.cli import usage_for_trace, rate
        self.assertEqual(usage_for_trace({"trace": [{"usage": {"input_tokens": 5, "output_tokens": 2}},
                                                  {"usage": {"input_tokens": 7, "output_tokens": 3}}]}),
                         {"input_tokens": 12, "output_tokens": 5})
        self.assertEqual(usage_for_trace({"usage": {"prompt_tokens": 12, "completion_tokens": 3,
                                                     "prompt_tokens_details": {"cached_tokens": 4}}}),
                         {"input_tokens": 12, "output_tokens": 3, "cached_input_tokens": 4})
        with self.assertRaises(Exception):
            rate("NaN")


if __name__ == "__main__":
    unittest.main()
