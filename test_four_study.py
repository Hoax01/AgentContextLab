import unittest

from examples.four_study.build import POLICIES, variants
from examples.four_study.report import GROUPS, summarize


class FourStudyTests(unittest.TestCase):
    def test_variants_keep_controls_and_separate_staleness(self):
        for policy in POLICIES.values():
            texts = variants(policy)
            self.assertEqual(texts["baseline"], texts["aa"])
            self.assertEqual(texts["no_context"], "")
            self.assertIn(policy["prescriptive"], texts["sections"])
            self.assertIn(policy["prescriptive"], texts["narrative"])
            self.assertIn(policy["prescriptive"], texts["expanded"])
            self.assertNotEqual(texts["baseline"], texts["stale"])
        self.assertEqual(GROUPS["Staleness"], ["baseline", "aa", "stale"])

    def test_paired_losses_and_infrastructure_errors(self):
        rows = [
            {"report": "r", "task": "x", "trial": 0, "variant": "baseline", "pass": True, "stop": "finish"},
            {"report": "r", "task": "x", "trial": 0, "variant": "stale", "pass": False, "stop": "finish"},
            {"report": "r", "task": "x", "trial": 1, "variant": "baseline", "pass": False, "stop": "agent_error"},
            {"report": "r", "task": "x", "trial": 1, "variant": "stale", "pass": False, "stop": "finish"},
        ]
        pairs = summarize(rows)["stale"]["paired"]
        self.assertEqual(pairs, {"loss": 1, "inconclusive": 1})
