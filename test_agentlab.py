import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from agentlab import agent, fixtures, worker
from agentlab.experiment import summarize, render


class AgentLabTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "workspace"
        fixtures.materialize(self.path, fixtures.BASELINE)
        self.task = next(t for t in fixtures.TASKS if t["id"] == "remaining_days")

    def test_fixture_is_initially_failing(self):
        grade = agent.grade(self.path, self.task)
        self.assertFalse(grade["hidden_ok"])
        self.assertFalse(grade["docs_ok"])
        self.assertTrue(grade["preserved"])

    def test_correct_edit_passes(self):
        source = fixtures.SOURCE.replace("return expiry_day - current_day", "return max(0, expiry_day - current_day)")
        (self.path / "src/inventory.py").write_text(source, encoding="utf-8")
        (self.path / "docs/rules.md").write_text(
            fixtures.DOC.replace(self.task["doc_old"], self.task["doc_new"]), encoding="utf-8")
        self.assertTrue(agent.grade(self.path, self.task)["pass"])

    def test_other_functions_preserved(self):
        source = fixtures.SOURCE.replace("return stock - reserved", "return stock")
        (self.path / "src/inventory.py").write_text(source, encoding="utf-8")
        self.assertFalse(agent.grade(self.path, self.task)["preserved"])

    def test_path_allowlist(self):
        for path in ("../outside", "AGENTS.md", "tests/public_cases.json", "C:/temp/x"):
            self.assertIn("error", agent.handle_action(self.path, self.task,
                                                      {"action": "write", "path": path, "content": "x"}))
        self.assertIn("error", agent.handle_action(self.path, self.task,
                                                  {"action": "read", "path": "../outside"}))

    def test_replace_requires_unique_match(self):
        for old in ("", "missing", "return"):
            result = agent.handle_action(self.path, self.task,
                                         {"action": "replace", "path": "src/inventory.py", "old": old, "new": "x"})
            self.assertIn("error", result)

    def test_worker_rejects_unsafe_code(self):
        for source in ("import os", "def f():\n    return __import__('os')",
                       "def f(x):\n    return x.__class__", "def f():\n    return open('x')",
                       "def f():\n    while True:\n        pass"):
            with self.subTest(source=source), self.assertRaises((ValueError, SyntaxError)):
                worker.validate(source)

    def test_agent_finishes_and_records_actions(self):
        replies = [
            json.dumps({"action": "replace", "path": "src/inventory.py",
                        "old": "return expiry_day - current_day", "new": "return max(0, expiry_day - current_day)"}),
            json.dumps({"action": "finish"}),
        ]
        with patch.object(agent, "call_model", side_effect=[(r, {}) for r in replies]):
            result = agent.run_agent("unused", self.path, self.task, 42, max_steps=3)
        self.assertEqual(result["stop"], "finish")
        self.assertEqual(len(result["trace"]), 2)

    def test_agent_step_limit(self):
        with patch.object(agent, "call_model", return_value=('{"action":"read","path":"AGENTS.md"}', {})):
            result = agent.run_agent("unused", self.path, self.task, 42, max_steps=2)
        self.assertEqual(result["stop"], "step_limit")

    def test_tool_instruction_mode_requires_read(self):
        actions = [{"action": "finish"}, {"action": "read", "path": "AGENTS.md"}, {"action": "finish"}]
        with patch.object(agent, "call_model", side_effect=[(json.dumps(a), {}) for a in actions]) as model:
            result = agent.run_agent("unused", self.path, self.task, 42, max_steps=3, instruction_mode="tool")
        self.assertIn("error", result["trace"][0]["result"])
        self.assertIn("content", result["trace"][1]["result"])
        self.assertEqual(result["stop"], "finish")
        self.assertNotIn(fixtures.BASELINE, model.call_args_list[0].args[1][0]["content"])

    def test_summary_pairs(self):
        rows = [{"task": "x", "trial": 0, "condition": "baseline", "pass": True},
                {"task": "x", "trial": 0, "condition": "candidate", "pass": False},
                {"task": "x", "trial": 1, "condition": "baseline", "pass": True}]
        self.assertEqual(summarize(rows)["outcomes"], {"regression": 1})

    def test_model_error_is_inconclusive(self):
        rows = [{"task": "x", "trial": 0, "condition": "baseline", "pass": True, "stop": "finish"},
                {"task": "x", "trial": 0, "condition": "candidate", "pass": False, "stop": "model_error"}]
        self.assertEqual(summarize(rows)["outcomes"], {"inconclusive": 1})

    def test_verification_must_follow_last_edit(self):
        task = next(t for t in fixtures.VERIFY_TASKS if t["id"] == "remaining_days")
        (self.path / "src/inventory.py").write_text(
            fixtures.SOURCE.replace("return expiry_day - current_day", "return max(0, expiry_day - current_day)"),
            encoding="utf-8")
        edit = {"action": {"action": "replace"}, "result": {"written": "src/inventory.py"}}
        check = {"action": {"action": "check"}, "result": {"ok": True}}
        self.assertFalse(agent.grade(self.path, task, [check, edit])["check_ok"])
        self.assertTrue(agent.grade(self.path, task, [edit, check])["pass"])

    def test_all_reference_fixes(self):
        replacements = {
            "order_total": ("return sum(prices)", "return sum(p * q for p, q in zip(prices, quantities))"),
            "can_reserve": ("return amount <= stock", "return amount > 0 and amount <= stock - reserved"),
            "remaining_days": ("return expiry_day - current_day", "return max(0, expiry_day - current_day)"),
            "low_stock_items": ("return items", "return [item for item in items if item < threshold]"),
        }
        for task in fixtures.TASKS:
            with self.subTest(task=task["id"]):
                old, new = replacements[task["id"]]
                (self.path / "src/inventory.py").write_text(fixtures.SOURCE.replace(old, new), encoding="utf-8")
                (self.path / "docs/rules.md").write_text(
                    fixtures.DOC.replace(task["doc_old"], task["doc_new"]), encoding="utf-8")
                self.assertTrue(agent.grade(self.path, task)["pass"])

    def test_policy_contract_uses_fixed_behavior_and_unchanged_docs(self):
        task = next(t for t in fixtures.POLICY_TASKS if t["id"] == "remaining_days")
        (self.path / "src/inventory.py").write_text(
            fixtures.SOURCE.replace("return expiry_day - current_day", "return max(0, expiry_day - current_day)"),
            encoding="utf-8")
        self.assertTrue(agent.grade(self.path, task)["pass"])
        (self.path / "docs/rules.md").write_text("Changed", encoding="utf-8")
        self.assertFalse(agent.grade(self.path, task)["docs_ok"])


if __name__ == "__main__":
    unittest.main()
