"""Unified command line for repository instruction evaluation."""
import argparse
from collections import defaultdict
from decimal import Decimal, InvalidOperation
import difflib
import hashlib
import json
from pathlib import Path
import re
import sys

from . import detector


def read_text(path):
    return path.read_text(encoding="utf-8-sig")


def guide_stats(text):
    return {"bytes": len(text.encode("utf-8")), "words": len(text.split()),
            "lines": len(text.splitlines()), "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest()}


def deduplicate(text):
    """Remove exact repeated prose paragraphs within the same heading section."""
    lines = text.splitlines(keepends=True)
    result, block, seen, removed = [], [], set(), 0
    fence = None

    def flush():
        nonlocal block, removed
        if not block:
            return
        raw = "".join(block)
        stripped = raw.strip()
        prose = bool(stripped) and all(
            line.strip() and not re.match(r"^(?:\s|[#>*+\-\d`~|])", line)
            for line in block
        )
        if prose and stripped in seen:
            removed += 1
        else:
            result.append(raw)
            if prose:
                seen.add(stripped)
        block = []

    for line in lines:
        marker = re.match(r"^\s*(`{3,}|~{3,})", line)
        if fence:
            result.append(line)
            if marker and marker.group(1)[0] == fence:
                fence = None
            continue
        if marker:
            flush()
            seen.clear()
            fence = marker.group(1)[0]
            result.append(line)
        elif re.match(r"^#{1,6}\s", line):
            flush()
            seen.clear()
            result.append(line)
        elif not line.strip():
            flush()
            result.append(line)
        else:
            block.append(line)
    flush()
    return "".join(result), removed


def inspect_guides(old, new=None):
    a = read_text(old)
    result = {"original": guide_stats(a), "token_count_note": "Words and bytes are size proxies, not model tokens."}
    if new:
        b = read_text(new)
        result["candidate"] = guide_stats(b)
        result["byte_change"] = result["candidate"]["bytes"] - result["original"]["bytes"]
        result["diff"] = "".join(difflib.unified_diff(a.splitlines(keepends=True), b.splitlines(keepends=True),
                                                     fromfile=str(old), tofile=str(new)))
    return result


def usage_for_trace(trace):
    def normalize(usage):
        result = {}
        for key, alias in (("input_tokens", "prompt_tokens"), ("output_tokens", "completion_tokens")):
            value = usage.get(key, usage.get(alias))
            if isinstance(value, int) and value >= 0:
                result[key] = value
        details = usage.get("prompt_tokens_details") or {}
        cached = usage.get("cached_input_tokens", details.get("cached_tokens") if isinstance(details, dict) else None)
        if isinstance(cached, int) and cached >= 0:
            result["cached_input_tokens"] = cached
        return result

    if isinstance(trace.get("usage"), dict) and trace["usage"]:
        return normalize(trace["usage"])
    usages = [normalize(s["usage"]) for s in trace.get("trace", [])
              if isinstance(s, dict) and isinstance(s.get("usage"), dict)]
    if not usages:
        return None
    keys = ("input_tokens", "cached_input_tokens", "output_tokens")
    return {k: sum(u[k] for u in usages) for k in keys if all(k in u for u in usages)}


def tradeoffs(report_path, rates=None):
    report_path = report_path.resolve()
    report = json.loads(read_text(report_path))
    verdict = detector.analyze(report)
    groups = defaultdict(list)
    for row in report["rows"]:
        groups[row["variant"]].append(row)
    variants = {}
    for name, rows in sorted(groups.items()):
        totals = dict(input_tokens=0, cached_input_tokens=0, output_tokens=0)
        known = dict.fromkeys(totals, 0)
        seconds = 0
        for row in rows:
            seconds += row.get("seconds", 0)
            path = (report_path.parent / row["trace"]).resolve()
            if not path.is_relative_to(report_path.parent):
                raise ValueError("Trace path escapes report directory")
            if not path.is_file():
                continue
            usage = usage_for_trace(json.loads(read_text(path))) or {}
            for key in totals:
                value = usage.get(key)
                if isinstance(value, int) and value >= 0:
                    totals[key] += value
                    known[key] += 1
        complete = {k: v if known[k] == len(rows) else None for k, v in totals.items()}
        entry = {"runs": len(rows), "passed": sum(bool(r["pass"]) for r in rows),
                 "seconds": round(seconds, 2), "tokens": complete, "usage_coverage": known}
        i, c, o = (complete[k] for k in totals)
        entry["uncached_input_tokens"] = i - c if i is not None and c is not None and i >= c else None
        if rates and all(v is not None for v in (entry["uncached_input_tokens"], c, o)):
            u_rate, c_rate, o_rate = rates
            entry["estimated_cost"] = str((entry["uncached_input_tokens"] * u_rate + c * c_rate + o * o_rate) / 1000000)
        variants[name] = entry
    comparisons = {}
    if "candidate" in variants:
        candidate = variants["candidate"]
        for reference in ("baseline", "aa"):
            if reference not in variants:
                continue
            old = variants[reference]
            delta = {"pass_rate_change": candidate["passed"] / candidate["runs"] - old["passed"] / old["runs"]}
            for key in ("input_tokens", "cached_input_tokens", "output_tokens", "uncached_input_tokens"):
                a = candidate.get(key) if key == "uncached_input_tokens" else candidate["tokens"][key]
                b = old.get(key) if key == "uncached_input_tokens" else old["tokens"][key]
                delta[key + "_per_run_change"] = ((a / candidate["runs"] - b / old["runs"]) /
                                                   (b / old["runs"])) if a is not None and b else None
            comparisons[reference] = delta
    return {"status": report["status"], "detector": verdict, "variants": variants, "candidate_vs": comparisons,
            "cost_note": "Costs use supplied rates per million tokens; missing usage remains unknown." if rates else
                         "No prices supplied. Token totals do not establish billed cost."}


def render_report(result):
    lines = ["# Instruction evaluation", "", "Status: " + result["status"],
             "Verdict: **" + result["detector"]["verdict"] + "**", "",
             "| Variant | Passed | Input | Cached | Uncached | Output | Seconds |",
             "|---|---:|---:|---:|---:|---:|---:|"]
    def show(v):
        return "unknown" if v is None else str(v)
    for name, row in result["variants"].items():
        t = row["tokens"]
        vals = (name, f"{row['passed']}/{row['runs']}", show(t["input_tokens"]), show(t["cached_input_tokens"]),
                show(row["uncached_input_tokens"]), show(t["output_tokens"]), show(row["seconds"]))
        lines.append("| " + " | ".join(vals) + " |")
    if result.get("candidate_vs"):
        lines += ["", "Candidate changes per run"]
        for reference, delta in result["candidate_vs"].items():
            parts = [f"pass rate {delta['pass_rate_change'] * 100:+.1f} percentage points"]
            for key in ("input_tokens", "uncached_input_tokens", "output_tokens"):
                change = delta[key + "_per_run_change"]
                parts.append(f"{key} {change * 100:+.1f}%" if change is not None else f"{key} unknown")
            lines.append("- vs " + reference + " " + ", ".join(parts))
    if any("estimated_cost" in row for row in result["variants"].values()):
        lines += ["", "Estimated costs at supplied rates"]
        lines += [f"- {name} {row['estimated_cost']}" for name, row in result["variants"].items() if "estimated_cost" in row]
    lines += ["", result["cost_note"], "",
              "A verdict is a review signal. Small samples and uncontrolled agent variation limit attribution.", ""]
    return "\n".join(lines)


def save_summary(report, directory, rates=None):
    result = tradeoffs(report, rates)
    directory.mkdir(parents=True, exist_ok=True)
    targets = [directory / "tradeoffs.json", directory / "tradeoffs.md"]
    if any(p.exists() for p in targets):
        raise FileExistsError("Tradeoff reports already exist in " + str(directory))
    for path, text in zip(targets, (json.dumps(result, indent=2), render_report(result))):
        with path.open("x", encoding="utf-8") as f:
            f.write(text)
    return result


def rate(value):
    try:
        n = Decimal(value)
        if not n.is_finite() or n < 0:
            raise ValueError()
        return n
    except (ValueError, InvalidOperation):
        raise argparse.ArgumentTypeError("Rates must be finite and nonnegative")


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    # Delegate the established comparison protocol and its exit codes.
    if argv and argv[0] == "compare":
        code = detector.main(argv)
        output_arg = next((a.split("=", 1)[1] for a in argv if a.startswith("--output=")), None)
        if "--output" in argv:
            output_arg = argv[argv.index("--output") + 1]
        if output_arg:
            output = Path(output_arg).resolve()
            reports = list((output / "runs").glob("*/report.json"))
            if len(reports) == 1:
                try:
                    save_summary(reports[0], output)
                except (OSError, ValueError, KeyError, TypeError) as exc:
                    print("Could not write tradeoff summary: " + str(exc), file=sys.stderr)
                    return 2
        return code
    parser = argparse.ArgumentParser(prog="agentlab", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("compare", help="Run trusted controlled comparisons", add_help=False)
    p = sub.add_parser("inspect", help="Inspect guide size and textual differences")
    p.add_argument("original", type=Path)
    p.add_argument("candidate", type=Path, nargs="?")
    p.add_argument("--json", action="store_true")
    p = sub.add_parser("suggest", help="Propose removal of exact repeated prose within a section")
    p.add_argument("original", type=Path)
    p.add_argument("--output", type=Path, required=True)
    p = sub.add_parser("report", help="Summarize an existing comparison")
    p.add_argument("report", type=Path)
    p.add_argument("--rates", nargs=3, type=rate, metavar=("UNCACHED", "CACHED", "OUTPUT"))
    p.add_argument("--json", action="store_true")
    p.add_argument("--output", type=Path, help="Write tradeoffs.json and tradeoffs.md to this directory")
    args = parser.parse_args(argv)
    try:
        if args.command == "inspect":
            result = inspect_guides(args.original, args.candidate)
            if args.json:
                print(json.dumps(result, indent=2))
            else:
                for key in ("original", "candidate"):
                    if key in result:
                        s = result[key]
                        print(f"{key} {s['bytes']} bytes, {s['words']} words, {s['lines']} lines")
                print(result["token_count_note"])
                if "diff" in result:
                    print(result["diff"], end="")
        elif args.command == "suggest":
            text, count = deduplicate(read_text(args.original))
            with args.output.open("x", encoding="utf-8", newline="") as f:
                f.write(text)
            print(f"Created {args.output} with {count} repeated paragraphs removed. Review meaning before use.")
        else:
            result = tradeoffs(args.report, args.rates)
            if args.output:
                save_summary(args.report, args.output, args.rates)
            print(json.dumps(result, indent=2) if args.json else render_report(result))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.error(str(exc))
    return 0
