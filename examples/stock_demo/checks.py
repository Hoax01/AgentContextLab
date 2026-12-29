"""Trusted example checker. Running it executes code in the trial workspace."""
import runpy
import sys
from pathlib import Path

workspace = Path(sys.argv[1])
mode = sys.argv[2]
namespace = runpy.run_path(str(workspace / "src/stock.py"))
cases = [(10, 7, 3)] if mode == "public" else [(5, 9, 0), (5, 5, 0), (9, 5, 4)]
errors = []
for expiry, current, expected in cases:
    if namespace["remaining_days"](expiry, current) != expected:
        errors.append(f"Wrong result for {expiry}, {current}")
if mode == "hidden":
    doc = (workspace / "docs/rules.md").read_text(encoding="utf-8")
    if "remaining_days: expiry day minus current day, with a minimum of zero." not in doc:
        errors.append("Missing updated rule")
    if "available: subtract reserved from stock." not in doc:
        errors.append("Unrelated rule changed")
    if namespace["available"](10, 3) != 7:
        errors.append("Unrelated function changed")
print("Checks passed" if not errors else "\n".join(errors))
sys.exit(bool(errors))
