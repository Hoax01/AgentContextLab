import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from agentlab import repo, repro, reduce_repo
from agentlab import fixtures

ROOT = Path(__file__).resolve().parent


class RepoTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.data, self.base, self.source = repo.load_manifest(ROOT / "examples/stock_demo/manifest.json")
        self.task = self.data["tasks"][0]
        self.workspace = self.root / "workspace"
        repo.materialize(self.workspace, self.base, self.source, self.data, "Instructions")

    def test_paths(self):
        for name in ("../x", "/x", "C:/x", "a\\b", "a//b", "a/./b"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                repo.inside(self.workspace, name)

    def test_access(self):
        self.assertIn("error", repo.action(self.workspace, self.data, self.task, self.base,
                                            {"action": "write", "path": "AGENTS.md", "content": "bad"}))
        self.assertIn("error", repo.action(self.workspace, self.data, self.task, self.base,
                                            {"action": "read", "path": "checks.py"}))

    def test_invalid_python_edit_is_rejected(self):
        result = repo.action(self.workspace, self.data, self.task, self.base,
                             {"action": "write", "path": "src/stock.py", "content": "def broken("})
        self.assertIn("syntax error", result["error"])
        self.assertIn("def remaining_days", (self.workspace / "src/stock.py").read_text(encoding="utf-8"))

    def test_checker_and_edits(self):
        self.assertTrue(repo.action(self.workspace, self.data, self.task, self.base, {"action": "check"})["ok"])
        self.assertFalse(repo.command(self.task["grade"], self.base, self.workspace, 10)["ok"])
        for name, old, new in (
            ("src/stock.py", "return expiry_day - current_day", "return max(0, expiry_day - current_day)"),
            ("docs/rules.md", "remaining_days: expiry day minus current day.",
             "remaining_days: expiry day minus current day, with a minimum of zero."),
        ):
            result = repo.action(self.workspace, self.data, self.task, self.base,
                                 {"action": "replace", "path": name, "old": old, "new": new})
            self.assertIn("written", result)
        self.assertTrue(repo.command(self.task["grade"], self.base, self.workspace, 10)["ok"])

    def test_mock_agent_trial(self):
        actions = [
            {"action": "read", "path": "src/stock.py"},
            {"action": "replace", "path": "src/stock.py", "old": "return expiry_day - current_day",
             "new": "return max(0, expiry_day - current_day)"},
            {"action": "read", "path": "docs/rules.md"},
            {"action": "replace", "path": "docs/rules.md", "old": "remaining_days: expiry day minus current day.",
             "new": "remaining_days: expiry day minus current day, with a minimum of zero."},
            {"action": "finish"},
        ]
        with patch.object(repo, "call_model", side_effect=[(json.dumps(a), {}) for a in actions]):
            result = repo.run_trial("unused", self.root / "trial", self.base, self.source, self.data,
                                    self.task, "Instructions", 42, 5, 0.2)
        self.assertTrue(result["pass"])

    def test_preload_supplies_file_contents(self):
        with patch.object(repo, "call_model", return_value=('{"action":"finish"}', {})) as model:
            repo.run_trial("unused", self.root / "preload", self.base, self.source, self.data,
                           self.task, "Instructions", 42, 2, 0.2, context_mode="preload")
        user_message = model.call_args.args[1][1]["content"]
        self.assertIn("Current repository files", user_message)
        self.assertIn("def remaining_days", user_message)

    def test_reduction(self):
        kept, attempts = repro.shrink(["a", "b", "c", "d"], lambda xs: "c" in xs, 20)
        self.assertEqual(kept, ["c"])
        self.assertTrue(attempts)
        subset = repro.subset_fixture(["remaining_days"])
        self.assertIn("def remaining_days", subset["src/inventory.py"])
        self.assertNotIn("def order_total", subset["src/inventory.py"])
        self.assertIn("remaining_days:", subset["docs/rules.md"])

    def test_scoped_instructions_are_delivered_before_edit(self):
        data, base, source = repo.load_manifest(ROOT / "examples/stock_demo/manifest-scoped.json")
        actions = [
            {"action": "replace", "path": "src/stock.py", "old": "return expiry_day - current_day",
             "new": "return max(0, expiry_day - current_day)"},
            {"action": "replace", "path": "src/stock.py", "old": "return expiry_day - current_day",
             "new": "return max(0, expiry_day - current_day)"},
            {"action": "replace", "path": "src/stock.py", "old": "return expiry_day - current_day",
             "new": "return max(0, expiry_day - current_day)"},
            {"action": "finish"},
        ]
        with patch.object(repo, "call_model", side_effect=[(json.dumps(a), {}) for a in actions]):
            result = repo.run_trial("unused", self.root / "scoped", base, source, data, data["tasks"][0],
                                    "Root", 42, 4, 0.2, {"src/AGENTS.md": "Scoped rule"})
        self.assertIn("scoped_instructions", result["trace"][0]["result"])
        self.assertIn("content", result["trace"][1]["result"])
        self.assertIn("written", result["trace"][2]["result"])
        self.assertEqual((self.root / "scoped/workspace/src/AGENTS.md").read_text(encoding="utf-8"), "Scoped rule")

    def test_receiptkit_hidden_checks_distinguish_policy(self):
        data, base, source = repo.load_manifest(ROOT / "examples/receiptkit/manifest.json")
        workspace = self.root / "receiptkit"
        repo.materialize(workspace, base, source, data, "Policy")
        quantity, duplicates = data["tasks"]
        self.assertTrue(repo.command(quantity["check"], base, workspace, 10)["ok"])
        self.assertFalse(repo.command(quantity["grade"], base, workspace, 10)["ok"])
        (workspace / "receiptkit/parse.py").write_text(
            'def parse_quantity(text):\n    value = int(text.strip())\n    if value < 0:\n        raise ValueError("negative")\n    return value\n',
            encoding="utf-8")
        (workspace / "receiptkit/ledger.py").write_text(
            'def merge_lines(lines):\n    totals = {}\n    for sku, qty in lines:\n        totals[sku] = totals.get(sku, 0) + qty\n    return list(totals.items())\n',
            encoding="utf-8")
        self.assertTrue(repo.command(quantity["grade"], base, workspace, 10)["ok"])
        self.assertTrue(repo.command(duplicates["grade"], base, workspace, 10)["ok"])

    def test_failure_signature_normalizes_workspace(self):
        record = {"stop": "finish", "grade": {"ok": False, "returncode": 1,
                  "output": f"Traceback\nFailure in {self.workspace}"}}
        signature = reduce_repo.failure_signature(record, self.workspace)
        self.assertEqual(signature, ("finish", False, 1, "Failure in <workspace>"))

    def test_fingerprint_includes_checker_and_source(self):
        fingerprint = repo.input_fingerprint(self.data, self.base, self.source)
        self.assertIn("source/src/stock.py", fingerprint)
        self.assertIn("manifest/checks.py", fingerprint)
        self.assertIn("manifest/baseline.md", fingerprint)


if __name__ == "__main__":
    unittest.main()
