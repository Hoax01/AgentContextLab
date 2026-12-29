import json
from pathlib import Path
import tempfile
import unittest

import report_view


class ReportViewTests(unittest.TestCase):
    def test_escapes_untrusted_trace_and_instructions(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "trace.json").write_text(json.dumps({"grade": {"ok": False},
                                                         "trace": [{"step": 0, "raw": "<script>alert(1)</script>"}]}),
                                             encoding="utf-8")
            report = {"status": "complete", "instructions": {"baseline": "a", "candidate": "<script>bad</script>"},
                      "rows": [{"task": "x", "trial": 0, "condition": "candidate", "pass": False,
                                "stop": "finish", "trace": "trace.json"}], "summary": {"pairs": []}}
            (root / "report.json").write_text(json.dumps(report), encoding="utf-8")
            html = report_view.render(root / "report.json")
            self.assertNotIn("<script>", html)
            self.assertIn("&lt;script&gt;", html)
            self.assertIn("Full trace JSON", html)

    def test_diff(self):
        self.assertIn("-old", report_view.diff("old", "new"))
        self.assertIn("+new", report_view.diff("old", "new"))


if __name__ == "__main__":
    unittest.main()
