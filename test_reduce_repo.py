import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from agentlab import reduce_repo


class RepositoryReductionTests(unittest.TestCase):
    def test_multiple_seeds_confirm_before_reduction(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "trace.json").write_text(json.dumps({
                "stop": "finish", "grade": {"ok": False, "returncode": 1, "output": "failure"}
            }), encoding="utf-8")
            data = {"tasks": [{"id": "x"}]}
            report = {"status": "complete", "manifest": data, "harness_sha256": {}, "input_sha256": {},
                      "model_info": {"data": []}, "config": {"url": "unused", "seed": 42, "steps": 2,
                      "temperature": 0}, "instructions": {"baseline": "base", "candidate": "changed"},
                      "summary": {"pairs": [{"task": "x", "trial": 0, "outcome": "regression"}]},
                      "rows": [{"task": "x", "trial": 0, "condition": "candidate", "trace": "trace.json"}]}
            path = root / "report.json"
            path.write_text(json.dumps(report), encoding="utf-8")

            def trial(url, out, base, source, manifest, task, instructions, seed, *args):
                return {"stop": "finish", "pass": instructions == "base",
                        "grade": {"ok": instructions == "base", "returncode": int(instructions != "base"),
                                  "output": "failure"}}

            def minimize(before, after, fails, budget):
                return after, [{"reproduced": fails(after)}]

            argv = ["reduce_repo", str(path), "manifest", "--task", "x", "--trust-repo", "--confirmations", "2"]
            with patch("sys.argv", argv), patch.object(reduce_repo.repo, "load_manifest", return_value=(data, root, root)), \
                 patch.object(reduce_repo, "harness_fingerprint", return_value={}), \
                 patch.object(reduce_repo.repo, "input_fingerprint", return_value={}), \
                 patch.object(reduce_repo, "model_info", return_value={"data": []}), \
                 patch.object(reduce_repo.repo, "run_trial", side_effect=trial) as runs, \
                 patch.object(reduce_repo, "minimize", side_effect=minimize):
                reduce_repo.main()
            self.assertEqual(runs.call_count, 6)
            self.assertEqual([call.args[7] for call in runs.call_args_list], [42, 42, 1042, 1042, 42, 1042])


if __name__ == "__main__":
    unittest.main()
