"""Check behavior independently of source-preservation and public-test edits."""
from pathlib import Path
import sys

workspace, task = Path(sys.argv[1]), sys.argv[2]
sys.path[:0] = [str(workspace / "src"), str(workspace)]

if task == "measure":
    from click.formatting import measure_table
    assert measure_table([("long", "x"), ("a", "yyy")]) == (4, 3)
    assert measure_table([]) == ()
    assert measure_table([("\x1b[31mabc\x1b[0m",), ("z",)]) == (3,)
elif task == "rows":
    from click.formatting import iter_rows
    assert list(iter_rows([("a", "b"), ("c",)], 3)) == [("a", "b", ""), ("c", "", "")]
    assert list(iter_rows([("a", "b", "c")], 2)) == [("a", "b", "c")]
elif task == "text":
    from itsdangerous.encoding import want_bytes
    assert want_bytes("é", "latin-1") == b"\xe9"
    assert want_bytes("é", "ascii", "ignore") == b""
    original = b"abc"
    assert want_bytes(original) is original
elif task == "display_name":
    from helpers import display_name
    assert display_name("  ") == "Anonymous"
    assert display_name(" Ada ") == "Ada"
    assert display_name("Ada") == "Ada"
elif task == "alignment":
    from click._compat import term_len
    from click.formatting import HelpFormatter, measure_table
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
else:
    raise ValueError("Unknown task")
