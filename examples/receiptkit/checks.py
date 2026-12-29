"""Trusted checker for the ReceiptKit fixture. Executes workspace code."""
from pathlib import Path
import sys
import unittest

workspace, task, mode = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
sys.path.insert(0, str(workspace))
if mode == "public":
    suite = unittest.defaultTestLoader.discover(str(workspace / "tests"))
    sys.exit(not unittest.TextTestRunner(verbosity=1).run(suite).wasSuccessful())

if task == "quantity":
    from receiptkit.parse import parse_quantity
    for value in ("-1", " -20 "):
        try:
            parse_quantity(value)
        except ValueError:
            continue
        raise AssertionError(f"Expected ValueError for {value!r}")
    assert parse_quantity("0") == 0
elif task == "duplicates":
    from receiptkit.ledger import merge_lines
    assert merge_lines([("B", 2), ("A", 1), ("B", 3)]) == [("B", 5), ("A", 1)]
    assert merge_lines([]) == []
else:
    raise ValueError("Unknown task")
print("Hidden checks passed")
