"""Aggregate completed fixed-policy reports and retain links to discordant pairs."""
import argparse
from collections import Counter, defaultdict
from fnmatch import fnmatch
import json
from pathlib import Path
from statistics import median
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from examples.study_analysis.audit_checks import audit

ERRORS = {"model_error", "agent_error"}


def load_group(directory, excludes=()):
    reports = []
    for path in sorted(directory.rglob("report.json")):
        if any(fnmatch(path.as_posix(), pattern) for pattern in excludes):
            continue
        report = json.loads(path.read_text(encoding="utf-8"))
        if "instructions" in report and "rows" in report:
            reports.append((path, report))
    return reports


def analyze(reports, audit_verification=False):
    stats = defaultdict(lambda: {"valid": 0, "pass": 0, "errors": 0, "pairs": Counter(),
                                 "verified": 0, "verification_measured": 0, "pass_and_verified": 0,
                                 "verification_pairs": Counter(), "stops": Counter(), "tokens": []})
    losses, warnings, task_rows, audits = [], [], [], []
    for path, report in reports:
        if report["status"] != "complete":
            warnings.append(f"Incomplete report excluded: {path}")
            continue
        rows = report["rows"]
        baseline = {(r["task"], r["trial"]): r for r in rows if r["variant"] == "baseline"}
        initial = {}
        for row in rows:
            name = row["variant"]
            item = stats[name]
            item["stops"][row["stop"]] += 1
            if row["stop"] in ERRORS:
                item["errors"] += 1
            else:
                item["valid"] += 1
                item["pass"] += bool(row["pass"])
            if row.get("tokens") is not None:
                item["tokens"].append(row["tokens"])
            verified = row.get("verification_observed")
            trace_path = path.parent / row["trace"]
            trace = json.loads(trace_path.read_text(encoding="utf-8"))
            if audit_verification and report["engine"] == "codex" and row["stop"] == "finish":
                result = audit(trace.get("events", []))
                audits.append({"trace": str(trace_path), "recorded": verified, **result})
                verified = result["observed"]
            if verified is not None:
                item["verification_measured"] += 1
                item["verified"] += bool(verified)
                item["pass_and_verified"] += bool(row["pass"] and verified)
            key = (row["task"], row["trial"])
            hashes = trace.get("initial_sha256")
            if key in initial and initial[key] != hashes:
                warnings.append(f"Initial source differs within pair: {trace_path}")
            initial[key] = hashes
            base = baseline.get(key)
            if base is None:
                item["pairs"]["unpaired"] += 1
                continue
            base_verified = base.get("verification_observed")
            if verified is not None and base_verified is not None:
                item["verification_pairs"]["both" if verified and base_verified else
                    "loss" if base_verified else "gain" if verified else "neither"] += 1
            if row["stop"] in ERRORS or base["stop"] in ERRORS:
                outcome = "inconclusive"
            elif base["pass"] and row["pass"]:
                outcome = "both_pass"
            elif base["pass"]:
                outcome = "loss"
            elif row["pass"]:
                outcome = "gain"
            else:
                outcome = "both_fail"
            item["pairs"][outcome] += 1
            task_rows.append({"report": str(path), "task": row["task"], "trial": row["trial"],
                              "variant": name, "outcome": outcome})
            if outcome in ("loss", "gain"):
                losses.append({"outcome": outcome, "variant": name, "task": row["task"],
                               "trial": row["trial"], "trace": str(trace_path),
                               "baseline_trace": str(path.parent / base["trace"])})
            for event in trace.get("events", []):
                command = event.get("item", {}).get("command", "")
                if "checks.py" in command or "upstream\\" in command.lower():
                    warnings.append(f"Review possible external fixture access: {trace_path}")
                    break
    return stats, losses, sorted(set(warnings)), task_rows, audits


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--group", action="append", required=True, help="NAME=directory of reports")
    parser.add_argument("--exclude", action="append", default=[], help="Glob matching report paths to exclude")
    parser.add_argument("--audit-verification", action="store_true",
                        help="Use a separate heuristic audit of Codex shell edits and successful test output")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    lines = ["# Fixed-policy study results", "",
             "Only complete reports are included. Loss and gain are paired against baseline.",
             "Counts are exploratory and repeated tasks are correlated.", ""]
    details = {}
    groups = defaultdict(dict)
    for group in args.group:
        name, directory = group.split("=", 1)
        for path, report in load_group(Path(directory), args.exclude):
            groups[name][path.resolve()] = report
    for name, paths in groups.items():
        reports = list(paths.items())
        stats, discordant, warnings, rows, audits = analyze(reports, args.audit_verification)
        details[name] = {"discordant": discordant, "warnings": warnings, "pairs": rows, "stats": stats,
                         "verification_audit": audits}
        lines += [f"## {name}", "", f"Reports found {len(reports)}", "",
                  "| Variant | Pass / valid | Loss | Gain | Both pass | Both fail | Observed check | Pass + check | Median tokens | Errors |",
                  "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
        order = ["baseline", "aa", "reordered", "concise", "minimal", "narrative", "expanded"]
        for variant in sorted(stats, key=lambda v: (order.index(v) if v in order else len(order), v)):
            item = stats[variant]
            p = item["pairs"]
            tokens = str(round(median(item["tokens"]))) if item["tokens"] else "—"
            lines.append(f"| {variant} | {item['pass']}/{item['valid']} | {p['loss']} | {p['gain']} | "
                         f"{p['both_pass']} | {p['both_fail']} | {item['verified']}/{item['verification_measured']} | "
                         f"{item['pass_and_verified']} | {tokens} | {item['errors']} |")
        lines += ["", f"Review warnings {len(warnings)}. Paired discordances and trace paths are in the JSON companion.", ""]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text("\n".join(lines), encoding="utf-8")
    args.output.with_suffix(".json").write_text(json.dumps(details, indent=2), encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
