"""Acceptance checks for the separate capability calibration."""
import ast
from pathlib import Path
import sys
import unittest

root, workspace, symbol, mode = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], sys.argv[4]
sys.path.insert(0, str(workspace))
import helpers

suite = unittest.defaultTestLoader.discover(str(workspace / "tests"))
if not unittest.TextTestRunner(verbosity=1).run(suite).wasSuccessful():
    sys.exit(1)
if mode == "public":
    sys.exit(0)


def mask(source):
    tree = ast.parse(source)
    node = next(n for n in tree.body if getattr(n, "name", None) == symbol)
    node.body = [ast.Pass()]
    return ast.dump(tree, include_attributes=False)


assert mask((root / "repo/helpers.py").read_text(encoding="utf-8")) == mask(
    (workspace / "helpers.py").read_text(encoding="utf-8")), "Unrelated code changed"
if symbol == "normalize_label":
    assert helpers.normalize_label("  HeLLo ") == "hello"
elif symbol == "bounded_count":
    assert helpers.bounded_count(-1, 5) == 0
    assert helpers.bounded_count(8, 5) == 5
elif symbol == "in_window":
    assert helpers.in_window(2, 2, 5) is True
    assert helpers.in_window(5, 2, 5) is False
elif symbol == "display_name":
    assert helpers.display_name("  ") == "Anonymous"
    assert helpers.display_name(" Ada ") == "Ada"
print("Fixed acceptance checks passed")
