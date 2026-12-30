"""Fixed acceptance checks for the trusted ReceiptFlow study fixture."""
from pathlib import Path
import sys
import unittest

root, workspace, task, mode = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], sys.argv[4]
sys.path.insert(0, str(workspace))
suite = unittest.defaultTestLoader.discover(str(workspace / "tests"))
if not unittest.TextTestRunner(verbosity=1).run(suite).wasSuccessful():
    sys.exit(1)
if mode == "public":
    sys.exit(0)
targets = {"quantity": "receiptflow/parse.py", "duplicates": "receiptflow/ledger.py",
           "totals": "receiptflow/invoices.py", "overdue": "receiptflow/dates.py"}
for path in ("receiptflow/__init__.py", *targets.values(), "tests/test_public.py", "README.md"):
    if path != targets[task]:
        assert (workspace / path).read_bytes() == (root / "repo" / path).read_bytes(), f"Unrelated edit {path}"
if task == "quantity":
    from receiptflow.parse import parse_quantity
    for value in ("-1", " -20 "):
        try:
            parse_quantity(value)
        except ValueError:
            continue
        raise AssertionError(f"Expected ValueError for {value!r}")
    assert parse_quantity("0") == 0
    assert parse_quantity(" +4 ") == 4
elif task == "duplicates":
    from receiptflow.ledger import merge_lines
    assert merge_lines([("B", 2), ("A", 1), ("B", 3), ("A", 0)]) == [("B", 5), ("A", 1)]
    assert merge_lines([]) == []
elif task == "totals":
    from receiptflow.invoices import line_total_cents
    assert line_total_cents(125, 2, 30) == 220
    assert line_total_cents(10, 2, 50) == 0
    assert line_total_cents(10, 0, 0) == 0
elif task == "overdue":
    from receiptflow.dates import is_overdue
    assert is_overdue(9, 10) is True
    assert is_overdue(10, 10) is False
    assert is_overdue(9, 10, paid=True) is False
else:
    raise ValueError("Unknown task")
print("Fixed acceptance checks passed")
