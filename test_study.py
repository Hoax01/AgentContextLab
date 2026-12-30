import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from agentlab import repo, study, study_report
from examples.policy_study.make_variants import variants

ROOT = Path(__file__).resolve().parent


class StudyTests(unittest.TestCase):
    def test_generated_controls_and_policy_coverage(self):
        from examples.policy_study.make_variants import POLICY
        texts = variants()
        self.assertEqual(texts["baseline"], texts["aa"])
        for clause in POLICY.values():
            for name in ("baseline", "reordered", "minimal", "narrative", "expanded"):
                self.assertIn(clause, texts[name])
        self.assertLess(len(texts["concise"]), len(texts["baseline"]))

    def test_edit_body_preserves_other_definitions_and_docstring(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "x.py"
            path.write_text('class C:\n    def f(self, x):\n        """Docs."""\n        return x\n\ndef other():\n    return 3\n',
                            encoding="utf-8")
            study.edit_body(path, "C.f", "return max(0, x)")
            text = path.read_text(encoding="utf-8")
            self.assertIn('"""Docs."""', text)
            self.assertIn("def other():\n    return 3", text)
            self.assertIn("        return max(0, x)", text)
            with self.assertRaises(ValueError):
                study.edit_body(path, "C.f", "return max(0, x)")

    def test_fixed_hidden_checks_with_reference_fixes(self):
        data, base, source = repo.load_manifest(ROOT / "examples/policy_study/manifest.json")
        fixes = {
            "quantity": "value = int(text.strip())\nif value < 0:\n    raise ValueError('negative')\nreturn value",
            "duplicates": "totals = {}\nfor sku, qty in lines:\n    totals[sku] = totals.get(sku, 0) + qty\nreturn list(totals.items())",
            "totals": "return max(0, unit_cents * quantity - discount_cents)",
            "overdue": "return not paid and due_day < today",
        }
        with tempfile.TemporaryDirectory() as tmp:
            for task in data["tasks"]:
                ws = Path(tmp) / task["id"]
                repo.materialize(ws, base, source, data, "Policy")
                self.assertFalse(repo.command(task["grade"], base, ws, 10)["ok"], task["id"])
                study.edit_body(ws / task["target"], task["symbol"], fixes[task["id"]])
                self.assertTrue(repo.command(task["grade"], base, ws, 10)["ok"], task["id"])

    def test_summary_excludes_infrastructure_failures(self):
        rows = [{"task": "a", "trial": 0, "variant": "baseline", "pass": True, "stop": "finish", "verification_observed": True},
                {"task": "a", "trial": 0, "variant": "aa", "pass": False, "stop": "agent_error", "verification_observed": None}]
        self.assertEqual(study_report.summarize({"rows": rows, "instructions": {"baseline": "", "aa": ""}})["aa"]["paired_vs_baseline"],
                         {"inconclusive": 1})


if __name__ == "__main__":
    unittest.main()
