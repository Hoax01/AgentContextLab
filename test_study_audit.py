import unittest

from examples.study_analysis.audit_checks import audit


def command(text, output="", code=0):
    return {"type": "item.completed", "item": {"type": "command_execution", "command": text,
                                               "aggregated_output": output, "exit_code": code}}


class AuditTests(unittest.TestCase):
    def test_shell_edit_and_successful_public_suite(self):
        events = [command("python -c 'p.write_bytes(data)'"),
                  command("python -m unittest discover", "Ran 2 tests in 0.01s\n\nOK")]
        self.assertTrue(audit(events)["observed"])

    def test_failed_suite_masked_by_git_status(self):
        events = [command("Set-Content file value"),
                  command("python -m unittest; git status", "Ran 2 tests in 0.01s\nFAILED")]
        self.assertFalse(audit(events)["observed"])

    def test_unknown_without_edit(self):
        self.assertIsNone(audit([command("python -m pytest", "2 passed")])["observed"])

    def test_edit_after_check(self):
        events = [command("pytest", "2 passed"), command("p.write_text(value)")]
        self.assertFalse(audit(events)["observed"])
