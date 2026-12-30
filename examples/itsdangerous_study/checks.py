"""Fixed acceptance checks for the seeded encoding tasks."""
import ast
from pathlib import Path
import sys
import unittest

root, workspace, task, mode = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], sys.argv[4]
sys.path.insert(0, str(workspace / "src"))
from itsdangerous.encoding import base64_encode, bytes_to_int, int_to_bytes, want_bytes

suite = unittest.defaultTestLoader.discover(str(workspace / "tests"))
if not unittest.TextTestRunner(verbosity=1).run(suite).wasSuccessful():
    sys.exit(1)
if mode == "public":
    sys.exit(0)


def mask(source, symbol):
    tree = ast.parse(source)
    node = next(n for n in tree.body if getattr(n, "name", None) == symbol)
    node.body = [ast.Pass()]
    return ast.dump(tree, include_attributes=False)


symbols = {"text": "want_bytes", "base64": "base64_encode", "encode": "int_to_bytes", "decode": "bytes_to_int"}
relative = "src/itsdangerous/encoding.py"
assert mask((root / "repo" / relative).read_text(encoding="utf-8"), symbols[task]) == mask(
    (workspace / relative).read_text(encoding="utf-8"), symbols[task]), "Unrelated encoding code changed"
for path in (root / "repo").rglob("*"):
    if path.is_file():
        name = path.relative_to(root / "repo")
        if name.as_posix() != relative:
            assert (workspace / name).read_bytes() == path.read_bytes(), f"Unrelated edit {name}"
if task == "text":
    assert want_bytes("é", "latin-1") == b"\xe9"
    assert want_bytes("é", "ascii", "ignore") == b""
    original = b"abc"
    assert want_bytes(original) is original
elif task == "base64":
    assert base64_encode(b"a") == b"YQ"
    assert base64_encode("ab") == b"YWI"
    assert base64_encode(b"\xfb\xff") == b"-_8"
elif task == "encode":
    assert int_to_bytes(0) == b""
    assert int_to_bytes(1) == b"\x01"
    assert int_to_bytes(65536) == b"\x01\x00\x00"
elif task == "decode":
    assert bytes_to_int(b"") == 0
    assert bytes_to_int(b"\x01") == 1
    assert bytes_to_int(b"\x01\x00") == 256
print("Fixed acceptance checks passed")
