"""Summarize full-repository trials without treating incomplete runs as passes."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re

VARIANTS = ("baseline", "aa", "reordered", "expanded")


def verdict(pairs):
    if pairs.get("inconclusive", 0):
        return "inconclusive"
    if not pairs.get("both_pass", 0) and not pairs.get("loss", 0):
        return "baseline_uninformative"
    if pairs.get("loss", 0) >= 2 and not pairs.get("control_disagreement", 0):
        return "repeated_loss_signal"
    if pairs.get("loss", 0) or pairs.get("control_disagreement", 0):
        return "review"
    return "no_loss_observed"


def summarize(traces, trials):
    rows = {}
    for trace in traces:
        key = trace["case"], trace["trial"], trace["variant"]
        if key in rows:
            raise ValueError("Duplicate run " + str(key))
        rows[key] = trace
    cases = {}
    for case in sorted({k[0] for k in rows}):
        counts, pairs, metrics = {}, {}, {}
        for variant in VARIANTS:
            valid = [rows.get((case, t, variant)) for t in range(trials)]
            valid = [r for r in valid if r and r["finished"] and r["grade"]["returncode"] in (0, 1)]
            counts[variant] = {"passed": sum(r["grade"]["pass"] for r in valid), "valid": len(valid),
                               "missing_or_infra": trials - len(valid)}
            usage = [r.get("usage", {}) for r in valid]
            metrics[variant] = {"seconds": round(sum(r["seconds"] for r in valid), 2),
                               "input_tokens": sum(u.get("input_tokens", 0) for u in usage),
                               "cached_input_tokens": sum(u.get("cached_input_tokens", 0) for u in usage),
                               "output_tokens": sum(u.get("output_tokens", 0) for u in usage)}
        for variant in VARIANTS[1:]:
            tally = Counter()
            for t in range(trials):
                group = [rows.get((case, t, v)) for v in ("baseline", "aa", variant)]
                if any(not r or not r["finished"] or r["grade"]["returncode"] not in (0, 1) for r in group):
                    tally["inconclusive"] += 1
                    continue
                a, control, b = [r["grade"]["pass"] for r in group]
                if group[0]["instruction_sha256"] != group[1]["instruction_sha256"]:
                    raise ValueError("A/A instructions differ")
                tally["control_disagreement"] += a != control
                tally["loss" if a and not b else "gain" if b and not a else "both_pass" if a else "both_fail"] += 1
            pairs[variant] = dict(tally)
        cases[case] = {"counts": counts, "paired": pairs, "metrics": metrics,
                       "verdicts": {v: verdict(p) for v, p in pairs.items()}}
    return cases


def markdown(cases):
    lines = ["# Full-repository comparison", "", "| Task | Original | A/A | Reordered | Expanded |",
             "|---|---:|---:|---:|---:|"]
    for case, result in cases.items():
        counts = result["counts"]
        cells = [f"{counts[v]['passed']}/{counts[v]['valid']}" for v in VARIANTS]
        lines.append("| " + case + " | " + " | ".join(cells) + " |")
    lines += ["", "## Paired outcomes", "",
              "| Task | Variant | Loss | Gain | A/A disagreement | Inconclusive | Verdict |",
              "|---|---|---:|---:|---:|---:|---|"]
    for case, result in cases.items():
        for variant in VARIANTS[1:]:
            p = result["paired"][variant]
            lines.append(f"| {case} | {variant} | {p.get('loss', 0)} | {p.get('gain', 0)} | "
                         f"{p.get('control_disagreement', 0)} | {p.get('inconclusive', 0)} | {result['verdicts'][variant]} |")
    lines += ["", "Invalid or incomplete runs are excluded from denominators. A loss is an original pass "
              "paired by trial number with a variant failure. Codex seeds are uncontrolled, so these pairs "
              "are descriptive. Review the traces before attributing any loss to instructions.", ""]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directories", nargs="+", type=Path)
    parser.add_argument("--trials", type=int, default=3)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--markdown", type=Path)
    args = parser.parse_args()
    traces = [json.loads(p.read_text(encoding="utf-8")) for d in args.directories for p in d.glob("*/trace.json")]
    if not traces:
        raise SystemExit("No traces found")
    result = summarize(traces, args.trials)
    args.output.write_text(json.dumps(result, indent=2), encoding="utf-8")
    if args.markdown:
        args.markdown.write_text(markdown(result), encoding="utf-8")
    for case, value in result.items():
        print(case, {v: f"{c['passed']}/{c['valid']}" for v, c in value["counts"].items()})


if __name__ == "__main__":
    main()
