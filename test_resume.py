import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from agentlab import experiment


class ResumeTests(unittest.TestCase):
    def test_model_identity_ignores_only_creation_timestamp(self):
        a = {"data": [{"id": "model", "created": 1, "meta": {"n_params": 10}}]}
        b = {"data": [{"id": "model", "created": 2, "meta": {"n_params": 10}}]}
        c = {"data": [{"id": "model", "created": 2, "meta": {"n_params": 11}}]}
        self.assertEqual(experiment.model_identity(a), experiment.model_identity(b))
        self.assertNotEqual(experiment.model_identity(a), experiment.model_identity(c))
        with self.assertRaises(ValueError):
            experiment.model_identity({"unavailable": True})

    def test_resume_skips_completed_conditions(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(experiment, "model_info", return_value={"id": "test"}):
            args = SimpleNamespace(resume=None, suite="verification", task=["remaining_days"], baseline=None,
                                   candidate=None, output=tmp, url="http://localhost", trials=1, seed=1,
                                   steps=2, temperature=0, reduction_budget=0, context_mode="preload")
            result = {"grade": {"pass": True}, "stop": "finish", "seconds": 0}
            with patch.object(experiment, "trial_run", side_effect=[result, RuntimeError("interrupted")]):
                with self.assertRaises(RuntimeError):
                    experiment.run(args)
            directory = next(Path(tmp).iterdir())
            report = json.loads((directory / "report.json").read_text(encoding="utf-8"))
            self.assertEqual(len(report["rows"]), 1)
            with patch.object(experiment, "trial_run", return_value=result) as trial:
                experiment.run(SimpleNamespace(resume=directory))
            self.assertEqual(trial.call_count, 1)
            report = json.loads((directory / "report.json").read_text(encoding="utf-8"))
            self.assertEqual(report["status"], "complete")
            self.assertEqual(len(report["rows"]), 2)

    def test_changed_harness_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "report.json").write_text(json.dumps({"schema_version": 2, "status": "running",
                                                             "harness_sha256": {}}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Harness changed"):
                experiment.run(SimpleNamespace(resume=tmp))


if __name__ == "__main__":
    unittest.main()
