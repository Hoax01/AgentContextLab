import unittest

from agentlab.detector import analyze


def report(outcomes):
    rows = []
    for trial, (old, aa, new) in enumerate(outcomes):
        for variant, value in zip(("baseline", "aa", "candidate"), (old, aa, new)):
            rows.append({"task": "task", "trial": trial, "variant": variant,
                         "pass": value is True, "stop": "agent_error" if value is None else "finish"})
    return {"status": "complete", "instruction_sha256": {"baseline": "same", "aa": "same", "candidate": "new"},
            "tasks": [{"id": "task"}],
            "config": {"trials": len(outcomes)}, "rows": rows}


class DetectorTests(unittest.TestCase):
    def test_harmless_and_repeated_loss(self):
        self.assertEqual(analyze(report([(True, True, True)] * 2))["verdict"], "no_regression_observed")
        self.assertEqual(analyze(report([(True, True, False)] * 2))["verdict"], "regression_signal")

    def test_noise_and_baseline_failure_need_review(self):
        self.assertEqual(analyze(report([(True, False, False), (True, True, False)]))["verdict"], "review")
        self.assertEqual(analyze(report([(False, False, False)] * 2))["verdict"], "review")
        self.assertEqual(analyze(report([(True, True, False), (True, True, True)]))["verdict"], "review")

    def test_infrastructure_and_missing_results_are_inconclusive(self):
        self.assertEqual(analyze(report([(True, None, False)] * 2))["verdict"], "inconclusive")
        data = report([(True, True, False)] * 2)
        data["rows"].pop()
        self.assertEqual(analyze(data)["verdict"], "inconclusive")
        data["rows"].append(data["rows"][0])
        with self.assertRaises(ValueError):
            analyze(data)

    def test_task_results_are_not_pooled_to_create_signal(self):
        data = report([(True, True, False), (True, True, True)])
        data["tasks"].append({"id": "other"})
        data["rows"] += [{**r, "task": "other"} for r in data["rows"]]
        self.assertEqual(analyze(data)["verdict"], "review")

    def test_rejects_nonidentical_control(self):
        data = report([(True, True, True)] * 2)
        data["instruction_sha256"]["aa"] = "different"
        with self.assertRaises(ValueError):
            analyze(data)
