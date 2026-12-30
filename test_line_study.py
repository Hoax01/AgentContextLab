from pathlib import Path
import tempfile
import unittest

from examples.line_study.run import edit_line, numbered


class LineStudyTests(unittest.TestCase):
    def test_numbered_edit_preserves_other_code(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "module.py"
            path.write_text("def first(x):\n    return x\n\ndef second():\n    return 2\n", encoding="utf-8")
            self.assertIn("2 |     return x", numbered(path, "first"))
            edit_line(path, "first", 2, "return max(0, x)")
            self.assertIn("    return max(0, x)", path.read_text(encoding="utf-8"))
            with self.assertRaises(ValueError):
                edit_line(path, "first", 5, "return 3")
            with self.assertRaises(ValueError):
                edit_line(path, "first", 2, "return x\nreturn 3")
