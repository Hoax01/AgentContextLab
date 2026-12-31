"""Compare measured agent usage and behavior for routed guidance."""
import argparse
from collections import defaultdict
from decimal import Decimal
import json
from pathlib import Path
from statistics import median
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from examples.cost_study.run import VARIANTS


def estimated_cost(tokens, rates):
    """Apply user-supplied prices per million uncached input, cached input and output."""
    uncached, cached, output = rates
    return (Decimal(tokens["uncached_input_tokens"]) * uncached +
            Decimal(tokens["cached_input_tokens"]) * cached +
            Decimal(tokens["output_tokens"]) * output) / Decimal(1_000_000)


def compare_usage(candidate, reference):
    """Compare per-valid-run averages so missing runs do not create apparent savings."""
    if not candidate["valid"] or not reference["valid"]:
        return None
    result = {}
    for key in ("input_tokens", "cached_input_tokens", "uncached_input_tokens", "output_tokens", "seconds"):
        a, b = candidate[key] / candidate["valid"], reference[key] / reference["valid"]
        result[key] = {"difference_per_run": round(a - b, 3),
                       "fraction_change": round((a - b) / b, 5) if b else None}
    return result


def read_traces(directories):
    rows = {}
    for directory in directories:
        for path in directory.glob("*/trace.json"):
            row = json.loads(path.read_text(encoding="utf-8"))
            key = row["case"], row["trial"], row["variant"]
            if key in rows:
                raise ValueError("Duplicate run " + str(key))
            rows[key] = row
    return rows


def valid(row):
    return bool(row and row["finished"] and row["grade"]["returncode"] in (0, 1))


def summarize(rows, trials):
    cases = {}
    for case in sorted({k[0] for k in rows}):
        variants = {}
        for variant in VARIANTS:
            selected = [rows.get((case, t, variant)) for t in range(trials)]
            selected = [r for r in selected if valid(r)]
            usages = [r["usage"] for r in selected]
            inputs = sum(u.get("input_tokens", 0) for u in usages)
            cached = sum(u.get("cached_input_tokens", 0) for u in usages)
            output = sum(u.get("output_tokens", 0) for u in usages)
            variants[variant] = {"valid": len(selected), "pass": sum(r["grade"]["pass"] for r in selected),
                                 "missing_or_infra": trials - len(selected), "input_tokens": inputs,
                                 "cached_input_tokens": cached, "uncached_input_tokens": inputs - cached,
                                 "output_tokens": output, "seconds": round(sum(r["seconds"] for r in selected), 2),
                                 "companion_mentions": sum(any(".agent-guidance" in e.get("item", {}).get("command", "")
                                     for e in r["events"] if e.get("type") == "item.completed") for r in selected)}
            variants[variant]["median_input_tokens"] = median([u.get("input_tokens", 0) for u in usages]) if usages else None
            variants[variant]["median_seconds"] = median([r["seconds"] for r in selected]) if selected else None
        paired = {}
        usage_deltas = {}
        for variant in ("aa", "compact"):
            counts = defaultdict(int)
            for t in range(trials):
                a, control, b = [rows.get((case, t, v)) for v in ("baseline", "aa", variant)]
                if not all(valid(r) for r in (a, control, b)):
                    counts["inconclusive"] += 1
                    continue
                if a["instruction_sha256"] != control["instruction_sha256"]:
                    raise ValueError("A/A instructions differ")
                x, y = a["grade"]["pass"], b["grade"]["pass"]
                counts["control_disagreement"] += x != control["grade"]["pass"]
                counts["loss" if x and not y else "gain" if y and not x else "both_pass" if x else "both_fail"] += 1
            paired[variant] = dict(counts)
            deltas = []
            for t in range(trials):
                a, b = rows.get((case, t, "baseline")), rows.get((case, t, variant))
                if valid(a) and valid(b):
                    deltas.append({"trial": t, "input_saved": a["usage"].get("input_tokens", 0) - b["usage"].get("input_tokens", 0),
                                   "output_saved": a["usage"].get("output_tokens", 0) - b["usage"].get("output_tokens", 0),
                                   "seconds_saved": round(a["seconds"] - b["seconds"], 2)})
            usage_deltas[variant] = deltas
        cases[case] = {"variants": variants, "paired": paired, "usage_deltas": usage_deltas}
    totals = {v: {k: sum(c["variants"][v][k] for c in cases.values()) for k in
                  ("valid", "pass", "missing_or_infra", "input_tokens", "cached_input_tokens",
                   "uncached_input_tokens", "output_tokens", "seconds", "companion_mentions")} for v in VARIANTS}
    for total in totals.values():
        total["seconds"] = round(total["seconds"], 2)
    comparisons = {ref: compare_usage(totals["compact"], totals[ref]) for ref in ("baseline", "aa")}
    return {"cases": cases, "totals": totals, "compact_vs": comparisons}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directories", nargs="+", type=Path)
    parser.add_argument("--trials", type=int, default=3)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--rates", type=Decimal, nargs=3, metavar=("UNCACHED", "CACHED", "OUTPUT"),
                        help="Optional hypothetical prices per million tokens")
    args = parser.parse_args()
    rows = read_traces(args.directories)
    if not rows:
        raise SystemExit("No traces found")
    result = summarize(rows, args.trials)
    if args.rates:
        if any(not r.is_finite() or r < 0 for r in args.rates):
            parser.error("Rates must be nonnegative")
        result["estimated_cost_at_supplied_rates"] = {v: str(estimated_cost(t, args.rates))
                                                     for v, t in result["totals"].items()}
        result["supplied_rates_per_million"] = list(map(str, args.rates))
    args.output.write_text(json.dumps(result, indent=2), encoding="utf-8")
    for v, t in result["totals"].items():
        print(v, f"{t['pass']}/{t['valid']}", "input", t["input_tokens"], "uncached", t["uncached_input_tokens"],
              "output", t["output_tokens"])

if __name__ == "__main__":
    main()
