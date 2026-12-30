import unittest
from receiptflow.parse import parse_quantity
from receiptflow.ledger import merge_lines
from receiptflow.invoices import line_total_cents
from receiptflow.dates import is_overdue


class PublicTests(unittest.TestCase):
    def test_quantity(self):
        self.assertEqual(parse_quantity(" 12 "), 12)

    def test_distinct_lines(self):
        self.assertEqual(merge_lines([("B", 2), ("A", 1)]), [("B", 2), ("A", 1)])

    def test_full_price(self):
        self.assertEqual(line_total_cents(125, 2), 250)

    def test_future_invoice(self):
        self.assertFalse(is_overdue(12, 10))
