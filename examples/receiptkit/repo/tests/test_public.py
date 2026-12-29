import unittest
from receiptkit.ledger import merge_lines
from receiptkit.parse import parse_quantity


class PublicTests(unittest.TestCase):
    def test_quantity(self):
        self.assertEqual(parse_quantity(" 12 "), 12)

    def test_unique_lines(self):
        self.assertEqual(merge_lines([("B", 2), ("A", 1)]), [("B", 2), ("A", 1)])


if __name__ == "__main__":
    unittest.main()
