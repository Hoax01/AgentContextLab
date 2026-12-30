"""Compare detector signals with separately executed behavior-only checks."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from agentlab.detector import analyze
from examples.detector_validation.run import TASKS, behavior


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    matrix, results = Counter(), []
    for name, (location, _) in TASKS.items():
        paths = list((args.directory / name / "runs").glob("*/report.json"))
        if len(paths) != 1:
            raise SystemExit("Expected one report for " + name)
        path = paths[0]
        report = json.loads(path.read_text(encoding="utf-8"))
        fixture = ROOT / "studies/fixtures" / location
        behavior_rows = []
        for row in report["rows"]:
            passed = behavior(path, row, fixture, name)
            behavior_rows.append({**row, "pass": row["stop"] == "finish" and passed})
        for variant in ("rewrite", "removed", "stale"):
            actual = analyze(report, new=variant)["verdict"]
            oracle = analyze({**report, "rows": behavior_rows}, new=variant)["verdict"]
            decisive = {"regression_signal", "no_regression_observed"}
            if oracle not in decisive:
                category = "oracle_undetermined"
            elif actual not in decisive:
                category = "detector_abstained"
            elif actual == oracle:
                category = "true_positive" if actual == "regression_signal" else "true_negative"
            else:
                category = "false_positive" if actual == "regression_signal" else "false_negative"
            matrix[category] += 1
            results.append({"repository": name, "change": variant, "detector": actual,
                            "behavior_reference": oracle, "category": category})
    output = {"counts": dict(matrix), "comparisons": results,
              "note": "Behavior reference uses the same paired decision rule with separate functional checks. "
                      "These are exploratory task-level comparisons, not independent ground truth."}
    (args.directory / "score.json").write_text(json.dumps(output, indent=2), encoding="utf-8")
    print(json.dumps(dict(matrix)))


if __name__ == "__main__":
    main()
