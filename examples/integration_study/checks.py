"""Fixed checks for the Click multi-file alignment task."""
import ast
from pathlib import Path
import sys
import unittest

root, workspace, task, mode = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], sys.argv[4]
sys.path.insert(0, str(workspace / "src"))
from click._compat import term_len
from click.formatting import HelpFormatter, measure_table

suite = unittest.defaultTestLoader.discover(str(workspace / "tests"))
if not unittest.TextTestRunner(verbosity=1).run(suite).wasSuccessful():
    sys.exit(1)
if mode == "public":
    sys.exit(0)


def mask(source, symbols):
    tree = ast.parse(source)
    for symbol in symbols:
        nodes = tree.body
        for name in symbol:
            node = next(n for n in nodes if getattr(n, "name", None) == name)
            nodes = node.body
        node.body = [ast.Pass()]
    return ast.dump(tree, include_attributes=False)


allowed = {"src/click/formatting.py": [("measure_table",), ("HelpFormatter", "write_dl")],
           "src/click/_compat.py": [("term_len",)]}
for path in (root / "repo").rglob("*"):
    if not path.is_file():
        continue
    name = path.relative_to(root / "repo").as_posix()
    if name in allowed:
        assert mask(path.read_text(encoding="utf-8"), allowed[name]) == mask(
            (workspace / name).read_text(encoding="utf-8"), allowed[name]), f"Unrelated code in {name}"
    else:
        assert path.read_bytes() == (workspace / name).read_bytes(), f"Unrelated edit {name}"
styled = "\x1b[31m-long\x1b[0m"
assert term_len(styled) == 5
assert measure_table([("-x", "a"), (styled, "bb"), ("-z", "c")]) == (5, 2)
assert measure_table([]) == ()
formatter = HelpFormatter(width=60)
formatter.write_dl([(styled, "first"), ("-x", "second")])
assert formatter.getvalue() == styled + "  first\n-x     second\n"
formatter = HelpFormatter(width=60)
formatter.write_dl([("-a", "first"), ("-bbb", "second")])
assert formatter.getvalue() == "-a    first\n-bbb  second\n"
print("Fixed acceptance checks passed")
