"""Summarize fixed-contract studies without treating failed infrastructure as model errors."""
import argparse
from collections import Counter
import json
from pathlib import Path


def summarize(report):
    rows = report["rows"]
    baseline = {(r["task"], r["trial"]): r for r in rows if r["variant"] == "baseline"}
    result = {}
    for variant in report["instructions"]:
        selected = [r for r in rows if r["variant"] == variant]
        outcomes = Counter()
        for row in selected:
            base = baseline.get((row["task"], row["trial"]))
            if not base:
                continue
            if row["stop"] in ("model_error", "agent_error") or base["stop"] in ("model_error", "agent_error"):
                outcomes["inconclusive"] += 1
            else:
                outcomes["both_pass" if base["pass"] and row["pass"] else
                         "loss" if base["pass"] else "gain" if row["pass"] else "both_fail"] += 1
        valid = [r for r in selected if r["stop"] not in ("model_error", "agent_error")]
        checks = [r["verification_observed"] for r in selected if r["verification_observed"] is not None]
        result[variant] = {"runs": len(selected), "valid": len(valid), "passed": sum(r["pass"] for r in valid),
                           "stops": dict(Counter(r["stop"] for r in selected)), "paired_vs_baseline": dict(outcomes),
                           "verification_observed": sum(checks) if checks else None,
                           "verification_measured": len(checks)}
    return result


def render(report):
    summary = summarize(report)
    lines = ["# Fixed-policy instruction study", "", f"Engine: {report['engine']}",
             f"Status: {report['status']}", "",
             "| Variant | Passed / valid | Loss | Gain | Both pass | Both fail | Inconclusive |",
             "|---|---:|---:|---:|---:|---:|---:|"]
    for name, row in summary.items():
        p = row["paired_vs_baseline"]
        lines.append(f"| {name} | {row['passed']}/{row['valid']} | {p.get('loss', 0)} | "
                     f"{p.get('gain', 0)} | {p.get('both_pass', 0)} | {p.get('both_fail', 0)} | {p.get('inconclusive', 0)} |")
    lines += ["", "Loss means baseline passed and the variant failed on the same task and repetition.",
              "Codex repetitions have no controlled model seed. Qwen uses the same seed per pair.",
              "Repeated tasks are correlated. These counts do not establish causality or semantic equivalence.",
              "Inspect traces for failures and the policy map for the intended equivalence."]
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    report = json.loads(args.report.read_text(encoding="utf-8"))
    text = render(report)
    args.report.with_name("summary.md").write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
