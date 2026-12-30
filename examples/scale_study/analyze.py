"""Summarize matched instruction effects by model and task."""
import argparse
from collections import Counter
import json
from pathlib import Path

CONDITIONS = ("useful", "missing", "conflicting")


def summarize(report):
    rows = {(r["task"], r["trial"], r["condition"]): r for r in report["rows"]}
    tasks = sorted({r["task"] for r in report["rows"]})
    per_task = {}
    for task in tasks:
        counts = {c: Counter() for c in CONDITIONS}
        paired = {c: Counter() for c in CONDITIONS[1:]}
        for trial in range(report["trials"]):
            group = [rows.get((task, trial, c)) for c in CONDITIONS]
            for condition, row in zip(CONDITIONS, group):
                counts[condition]["total"] += 1
                if row is None or row["stop"] == "model_error":
                    counts[condition]["infrastructure_error"] += 1
                else:
                    counts[condition]["valid"] += 1
                    counts[condition]["pass"] += bool(row["pass"])
            for condition, row in zip(CONDITIONS[1:], group[1:]):
                base = group[0]
                if any(r is None or r["stop"] == "model_error" for r in (base, row)):
                    paired[condition]["inconclusive"] += 1
                else:
                    a, b = base["pass"], row["pass"]
                    paired[condition]["both_pass" if a and b else "useful_only" if a else "other_only" if b else "both_fail"] += 1
        per_task[task] = {"counts": counts, "paired": paired}
    totals = {c: Counter() for c in CONDITIONS}
    pairs = {c: Counter() for c in CONDITIONS[1:]}
    for task in per_task.values():
        for c in CONDITIONS:
            totals[c].update(task["counts"][c])
        for c in CONDITIONS[1:]:
            pairs[c].update(task["paired"][c])
    return {"status": report.get("status", "incomplete"), "counts": totals, "paired": pairs, "tasks": per_task}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    results = {}
    for path in sorted(args.directory.glob("*/report.json")):
        report = json.loads(path.read_text(encoding="utf-8"))
        results[report["model"]] = summarize(report)
    if not results:
        raise SystemExit("No model reports found")
    args.output.write_text(json.dumps(results, indent=2), encoding="utf-8")
    for model, result in results.items():
        print(model, {c: f"{result['counts'][c]['pass']}/{result['counts'][c]['valid']}" for c in CONDITIONS})


if __name__ == "__main__":
    main()
