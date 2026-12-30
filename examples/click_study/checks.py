"""Acceptance checks for seeded Click formatting tasks."""
import ast
from pathlib import Path
import sys
import unittest

root, workspace, task, mode = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], sys.argv[4]
sys.path.insert(0, str(workspace / "src"))
from click.formatting import HelpFormatter, iter_rows, measure_table, wrap_text

suite = unittest.defaultTestLoader.discover(str(workspace / "tests"))
if not unittest.TextTestRunner(verbosity=1).run(suite).wasSuccessful():
    sys.exit(1)
if mode == "public":
    sys.exit(0)

def mask(source, symbol):
    tree = ast.parse(source)
    nodes = tree.body
    for part in symbol.split("."):
        node = next(n for n in nodes if getattr(n, "name", None) == part)
        nodes = node.body
    node.body = [ast.Pass()]
    return ast.dump(tree, include_attributes=False)

symbols = {"measure": "measure_table", "rows": "iter_rows", "wrap": "wrap_text",
           "usage": "HelpFormatter.write_usage"}
original = (root / "repo/src/click/formatting.py").read_text(encoding="utf-8")
current = (workspace / "src/click/formatting.py").read_text(encoding="utf-8")
assert mask(original, symbols[task]) == mask(current, symbols[task]), "Unrelated formatting code changed"
for path in (root / "repo").rglob("*"):
    if path.is_file():
        name = path.relative_to(root / "repo")
        if name.as_posix() != "src/click/formatting.py":
            assert (workspace / name).read_bytes() == path.read_bytes(), f"Unrelated edit {name}"

if task == "measure":
    assert measure_table([("long", "x"), ("a", "yyy")]) == (4, 3)
    assert measure_table([]) == ()
    assert measure_table([("\x1b[31mabc\x1b[0m",), ("z",)]) == (3,)
elif task == "rows":
    assert list(iter_rows([("a", "b"), ("c",)], 3)) == [("a", "b", ""), ("c", "", "")]
    assert list(iter_rows([("a", "b", "c")], 2)) == [("a", "b", "c")]
elif task == "wrap":
    assert wrap_text("abcdefghij", width=4) == "abcdefghij"
    assert wrap_text("one two\n\nthree four", width=6, preserve_paragraphs=True) == "one\ntwo\n\nthree\nfour"
elif task == "usage":
    formatter = HelpFormatter(width=50)
    formatter.write_usage("prog", "")
    assert formatter.getvalue() == "Usage: prog\n"
    formatter = HelpFormatter(width=50)
    formatter.write_usage("prog", "FILE")
    assert formatter.getvalue() == "Usage: prog FILE\n"
print("Fixed acceptance checks passed")
