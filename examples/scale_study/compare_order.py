"""Compare saved useful and reordered runs with matching task and trial IDs."""
import argparse
from collections import Counter
import json
from pathlib import Path


def compare(base, reordered):
    if base["trials"] != reordered["trials"] or base["model"] != reordered["model"]:
        raise ValueError("Model and trial counts must match")
    a = {(r["task"], r["trial"]): r for r in base["rows"] if r["condition"] == "useful"}
    b = {(r["task"], r["trial"]): r for r in reordered["rows"] if r["condition"] == "reordered"}
    totals = Counter()
    tasks = {}
    for key in sorted(a.keys() | b.keys()):
        x, y = a.get(key), b.get(key)
        if not x or not y or any(r["stop"] == "model_error" for r in (x, y)):
            outcome = "inconclusive"
        else:
            outcome = ("both_pass" if x["pass"] and y["pass"] else "original_only" if x["pass"]
                       else "reordered_only" if y["pass"] else "both_fail")
        totals[outcome] += 1
        tasks.setdefault(key[0], Counter())[outcome] += 1
    return {"paired": totals, "tasks": tasks}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("reordered", nargs="+", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    results = {}
    for directory in args.reordered:
        for path in sorted(directory.glob("*/report.json")):
            report = json.loads(path.read_text(encoding="utf-8"))
            model = report["model"]
            base = json.loads((args.base / model / "report.json").read_text(encoding="utf-8"))
            results[model] = compare(base, report)
    if not results:
        raise SystemExit("No reordered reports found")
    args.output.write_text(json.dumps(results, indent=2), encoding="utf-8")
    for model, result in results.items():
        print(model, dict(result["paired"]))


if __name__ == "__main__":
    main()
