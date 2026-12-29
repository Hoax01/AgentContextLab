"""Summarize paired outcomes and trace costs from a saved experiment."""
import argparse
from collections import Counter
import json
from pathlib import Path
from statistics import mean
from .metrics import paired_effect


def analyze(path):
    report = json.loads(path.read_text(encoding="utf-8"))
    result = {"status": report["status"], "conditions": {}, "pairs": report.get("summary", {}).get("outcomes", {}),
              "paired_effect": paired_effect(report["rows"])}
    for condition in ("baseline", "candidate"):
        rows = [r for r in report["rows"] if r["condition"] == condition]
        grades = [r["grade"] for r in rows if "grade" in r]
        keys = sorted({k for g in grades for k, v in g.items() if isinstance(v, bool) and k != "pass"})
        tokens, calls, errors = 0, 0, 0
        for row in rows:
            trace = json.loads((path.parent / row["trace"]).read_text(encoding="utf-8"))["trace"]
            for step in trace:
                if "usage" in step:
                    calls += 1
                    tokens += step["usage"].get("total_tokens", 0)
                if "error" in step or (isinstance(step.get("result"), dict) and "error" in step["result"]):
                    errors += 1
        seconds = [r["seconds"] for r in rows if "seconds" in r]
        result["conditions"][condition] = {
            "runs": len(rows), "passed": sum(r["pass"] for r in rows),
            "stops": dict(Counter(r["stop"] for r in rows)),
            "grade_components": {k: sum(g.get(k) is True for g in grades) for k in keys},
            "model_calls": calls, "tokens_reported": tokens, "tool_or_model_errors": errors,
            "mean_seconds": round(mean(seconds), 2) if seconds else None,
        }
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    print(json.dumps(analyze(args.report.resolve()), indent=2))


if __name__ == "__main__":
    main()
