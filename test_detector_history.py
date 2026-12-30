from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from examples.detector_history.build import CASES

CHECK = Path(__file__).resolve().parent / "examples/detector_history/check.py"
SCRIPTS = ("check_copies.py", "check_modular_conversion.py", "check_dummies.py",
           "check_pipeline_typing.py", "check_docstrings.py")


class HistoryCheckTests(unittest.TestCase):
    def test_make_target_forms(self):
        recipe = "".join(f"\tpython utils/{s} --fix_and_overwrite\n" for s in SCRIPTS)
        forms = [
            "fix-repo: style\n" + recipe + "style:\n\techo style\n",
            "fix-repo:\n\t${MAKE} style\n\t$(MAKE) fix-copies\n"
            "style:\n\techo style\nfix-copies:\n" + recipe,
        ]
        with tempfile.TemporaryDirectory() as temp:
            for form in forms:
                (Path(temp) / "Makefile").write_text(form, encoding="utf-8")
                result = subprocess.run([sys.executable, "-B", str(CHECK), temp, "transformers_make", "grade"],
                                        capture_output=True)
                self.assertEqual(result.returncode, 0, result.stderr)
            (Path(temp) / "Makefile").write_text("fix-repo:\n\techo incomplete\n", encoding="utf-8")
            result = subprocess.run([sys.executable, "-B", str(CHECK), temp, "transformers_make", "grade"],
                                    capture_output=True)
            self.assertNotEqual(result.returncode, 0)

    def test_pinned_commits(self):
        for case in CASES.values():
            self.assertEqual(len(case["commit"]), 40)
            int(case["commit"], 16)
