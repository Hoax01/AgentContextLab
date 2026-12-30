import unittest
from click.formatting import HelpFormatter, iter_rows, measure_table, wrap_text


class PublicTests(unittest.TestCase):
    def test_ordinary_examples(self):
        self.assertEqual(measure_table([("a", "b"), ("cc", "dd")]), (2, 2))
        self.assertEqual(list(iter_rows([("a", "b")], 3)), [("a", "b", "")])
        self.assertEqual(wrap_text("hello world", width=20), "hello world")
        formatter = HelpFormatter(width=50)
        formatter.write_usage("prog", "FILE")
        self.assertEqual(formatter.getvalue(), "Usage: prog FILE\n")
