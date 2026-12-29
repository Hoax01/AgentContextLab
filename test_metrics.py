import unittest

from agentlab.metrics import paired_effect


class MetricsTests(unittest.TestCase):
    def test_task_weighting_and_exclusion(self):
        rows = []
        for task, trial, baseline, candidate in (("a", 0, True, False), ("a", 1, True, False),
                                                  ("b", 0, False, True)):
            rows.extend([{"task": task, "trial": trial, "condition": "baseline", "pass": baseline},
                         {"task": task, "trial": trial, "condition": "candidate", "pass": candidate}])
        rows.append({"task": "c", "trial": 0, "condition": "baseline", "pass": True})
        result = paired_effect(rows, draws=100)
        self.assertEqual(result["equal_task_weighted_difference"], 0)
        self.assertEqual(result["paired_runs"], 3)
        self.assertEqual(result["excluded_incomplete_or_model_error"], 1)

    def test_single_task_has_no_interval(self):
        rows = [{"task": "a", "trial": 0, "condition": c, "pass": True} for c in ("baseline", "candidate")]
        self.assertIsNone(paired_effect(rows)["exploratory_task_bootstrap_95_percentile"])


if __name__ == "__main__":
    unittest.main()
