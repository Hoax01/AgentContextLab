import unittest
import lab
import reduce


class LabTests(unittest.TestCase):
    def test_grading(self):
        task = lab.TASKS[0]
        files = {"settings.py": 'defaults = {"timeout": 30}\n',
                 "README.md": '# Settings\n\ntimeout: 30\n'}
        self.assertTrue(lab.grade(task, files)["pass"])
        self.assertFalse(lab.grade(task, {"settings.py": files["settings.py"]})["pass"])
        self.assertFalse(lab.grade(task, {"settings.py": 'raise RuntimeError()'})["code_ok"])

    def test_reject_paths(self):
        with self.assertRaises(ValueError):
            lab.parse_edits('{"files":{"../outside.py":"x"}}')

    def test_reduction(self):
        before = "base\n"
        after = "base\nnoise\nbad rule\n"
        reduced, attempts = reduce.minimize(before, after, lambda s: "bad rule" in s, 10)
        self.assertIn("bad rule", reduced)
        self.assertNotIn("noise", reduced)
        self.assertTrue(attempts)

    def test_reconstruct(self):
        for before, after in [("a\nb\n", "a\nx\ny\nb\n"), ("a\nb\n", "b\n"), ("a\n", "z\n")]:
            lines, edits = reduce.changes(before, after)
            self.assertEqual(reduce.apply_changes(lines, edits, set(range(len(edits)))), after)
            self.assertEqual(reduce.apply_changes(lines, edits, set()), before)


if __name__ == "__main__":
    unittest.main()
