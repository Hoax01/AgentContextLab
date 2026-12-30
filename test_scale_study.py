import unittest

from examples.scale_study.analyze import summarize
from examples.scale_study.run import RULES, normalize_response


class ScaleStudyTests(unittest.TestCase):
    def test_response_indentation(self):
        self.assertEqual(normalize_response("    value = 1\n    if value:\n        return value"),
                         "value = 1\nif value:\n    return value")
        self.assertEqual(normalize_response("```python\n    return 1\n```"), "return 1")

    def test_paired_effects_and_errors(self):
        rows = [
            {"task": "x", "trial": 0, "condition": "useful", "pass": True, "stop": "finish"},
            {"task": "x", "trial": 0, "condition": "missing", "pass": False, "stop": "finish"},
            {"task": "x", "trial": 0, "condition": "conflicting", "pass": False, "stop": "invalid_edit"},
            {"task": "x", "trial": 1, "condition": "useful", "pass": True, "stop": "finish"},
            {"task": "x", "trial": 1, "condition": "missing", "pass": False, "stop": "model_error"},
        ]
        result = summarize({"status": "complete", "trials": 2, "rows": rows})
        self.assertEqual(result["paired"]["missing"]["useful_only"], 1)
        self.assertEqual(result["paired"]["missing"]["inconclusive"], 1)
        self.assertEqual(result["counts"]["conflicting"]["valid"], 1)

    def test_rules_have_distinct_conflicts(self):
        self.assertEqual(set(RULES), {"quantity", "duplicates", "totals", "overdue"})
        for good, conflict in RULES.values():
            self.assertNotEqual(good, conflict)
