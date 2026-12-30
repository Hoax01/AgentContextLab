"""Summarize the four context experiments without pooling stale policies with rewrites."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
from statistics import median
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from examples.study_analysis.audit_checks import audit

GROUPS = {
    "Structure": ["baseline", "aa", "sections", "narrative"],
    "Style": ["baseline", "aa", "descriptive", "prohibitive", "conditional"],
    "Context quantity and relevance": ["baseline", "aa", "expanded", "noisy", "no_context"],
    "Staleness": ["baseline", "aa", "stale"],
}
ERRORS = {"model_error", "agent_error"}


def collect(directory):
    rows, files, warnings = [], [], []
    for path in sorted(directory.rglob("report.json")):
        report = json.loads(path.read_text(encoding="utf-8"))
        if report["status"] != "complete":
            warnings.append("Incomplete " + str(path))
            continue
        files.append({"path": path.relative_to(ROOT).as_posix(),
                      "sha256": hashlib.sha256(path.read_bytes()).hexdigest()})
        for row in report["rows"]:
            row = dict(row)
            row["report"] = path.relative_to(ROOT).as_posix()
            if report["engine"] == "codex" and row["stop"] not in ERRORS:
                trace = json.loads((path.parent / row["trace"]).read_text(encoding="utf-8"))
                row["verified"] = audit(trace.get("events", []))["observed"]
            else:
                row["verified"] = None
            rows.append(row)
    return rows, files, warnings


def summarize(rows, real_only=False):
    if real_only:
        rows = [r for r in rows if r["task"] != "display_name"]
    baseline = {(r["report"], r["task"], r["trial"]): r for r in rows if r["variant"] == "baseline"}
    out = {}
    for variant in dict.fromkeys(v for group in GROUPS.values() for v in group):
        selected = [r for r in rows if r["variant"] == variant]
        valid = [r for r in selected if r["stop"] not in ERRORS]
        pairs = Counter()
        for row in selected:
            base = baseline.get((row["report"], row["task"], row["trial"]))
            if not base or base["stop"] in ERRORS or row["stop"] in ERRORS:
                pairs["inconclusive"] += 1
            else:
                pairs["both_pass" if base["pass"] and row["pass"] else "loss" if base["pass"]
                      else "gain" if row["pass"] else "both_fail"] += 1
        tokens = [r["tokens"] for r in valid if r.get("tokens") is not None]
        verified = [r["verified"] for r in valid if r.get("verified") is not None]
        out[variant] = {"passed": sum(r["pass"] for r in valid), "valid": len(valid),
                        "errors": len(selected) - len(valid), "paired": dict(pairs),
                        "median_tokens": median(tokens) if tokens else None,
                        "verified": sum(verified), "verification_measured": len(verified),
                        "stops": dict(Counter(r["stop"] for r in selected))}
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "studies/four-summary.md")
    parser.add_argument("--require-complete", action="store_true")
    parser.add_argument("--functional", type=Path, help="Offline functional audit JSON")
    parser.add_argument("--include-matched", action="store_true", help="Include Codex direct-editor runs")
    args = parser.parse_args()
    lines = ["# Four context experiments", "",
             "Pass means the agent finished and fixed current-specification checks passed.",
             "Loss and gain are paired by task and repetition. Codex seeds are uncontrolled.",
             "Stale deliberately changes the policy. No-context removes all guidance.", ""]
    details = {}
    functional = {}
    changes = {}
    if args.functional:
        for record in json.loads(args.functional.read_text(encoding="utf-8")):
            key = (record["report"], record["task"], record["trial"], record["variant"])
            functional[key] = record["behavior_pass"]
            changes[key] = record["other_changed_files"]
    engines = ("codex", "qwen", "codex-direct") if args.include_matched else ("codex", "qwen")
    for engine in engines:
        rows, files, warnings = collect(ROOT / "studies" / ("four-" + engine + "-v3"))
        expected = 5 if engine == "codex" else 4
        if args.require_complete and (warnings or len(files) != expected or len(rows) != expected * 22):
            parser.error(f"{engine} study is incomplete")
        details[engine] = {"reports": files, "warnings": warnings}
        for subset in ("real", "all"):
            stats = summarize(rows, real_only=subset == "real")
            details[engine][subset] = stats
            lines += [f"## {engine} {subset}", ""]
            for name, variants in GROUPS.items():
                lines += [f"### {name}", "", "| Variant | Pass / valid | Loss | Gain | Both fail | Observed check | Median tokens | Errors |",
                          "|---|---:|---:|---:|---:|---:|---:|---:|"]
                for variant in variants:
                    s = stats[variant]
                    p = s["paired"]
                    observed = f"{s['verified']}/{s['verification_measured']}" if s["verification_measured"] else "N/A"
                    lines.append(f"| {variant} | {s['passed']}/{s['valid']} | {p.get('loss', 0)} | "
                                 f"{p.get('gain', 0)} | {p.get('both_fail', 0)} | {observed} | {s['median_tokens']} | {s['errors']} |")
                lines.append("")
            if functional:
                behavior_rows = []
                for row in rows:
                    key = (row["report"], row["task"], row["trial"], row["variant"])
                    if key not in functional:
                        parser.error("Functional audit is missing a run")
                    behavior_rows.append({**row, "pass": row["stop"] == "finish" and functional[key]})
                behavior = summarize(behavior_rows, real_only=subset == "real")
                details[engine][subset + "_behavior"] = behavior
                edit_counts = Counter()
                for row in rows:
                    if subset == "real" and row["task"] == "display_name":
                        continue
                    key = (row["report"], row["task"], row["trial"], row["variant"])
                    if changes[key]:
                        edit_counts[row["variant"]] += 1
                details[engine][subset + "_other_edit_runs"] = dict(edit_counts)
                lines += ["### Behavior only", "", "| Variant | Pass / valid | Loss | Gain | Both fail |",
                          "|---|---:|---:|---:|---:|"]
                for variant, s in behavior.items():
                    p = s["paired"]
                    lines.append(f"| {variant} | {s['passed']}/{s['valid']} | {p.get('loss', 0)} | "
                                 f"{p.get('gain', 0)} | {p.get('both_fail', 0)} |")
                lines.append("")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text("\n".join(lines), encoding="utf-8")
    args.output.with_suffix(".json").write_text(json.dumps(details, indent=2), encoding="utf-8")
    print(args.output)


if __name__ == "__main__":
    main()
