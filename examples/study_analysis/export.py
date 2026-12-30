"""Export compact, reviewable results without raw agent transcripts or login files."""
import argparse
import hashlib
import json
from pathlib import Path
from statistics import median
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from examples.study_analysis.analyze import analyze, load_group


def relative(path):
    return path.resolve().relative_to(ROOT).as_posix()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--group", action="append", required=True, help="NAME=directory")
    parser.add_argument("--exclude", action="append", default=[])
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    groups = {}
    for spec in args.group:
        name, folder = spec.split("=", 1)
        group = groups.setdefault(name, {})
        for path, report in load_group(Path(folder), args.exclude):
            if report["status"] == "complete":
                group[path.resolve()] = report
    export = {"description": "Fixed-policy study; Codex verification uses an offline heuristic audit.",
              "groups": {}}
    for name, reports in groups.items():
        stats, _, warnings, _, audits = analyze(list(reports.items()), audit_verification=True)
        for item in stats.values():
            tokens = item.pop("tokens")
            item["median_tokens"] = median(tokens) if tokens else None
        records = []
        for path, report in reports.items():
            records.append({"report": relative(path), "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                            "engine": report["engine"], "tasks": [t["id"] for t in report["tasks"]],
                            "rows": [{k: row.get(k) for k in ("task", "trial", "variant", "pass", "stop", "tokens")}
                                     for row in report["rows"]]})
        for audit in audits:
            audit["trace"] = relative(Path(audit["trace"]))
        export["groups"][name] = {"stats": stats, "reports": records, "warnings": len(warnings),
                                   "verification_audit": audits}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(export, indent=2), encoding="utf-8")
    print(args.output)


if __name__ == "__main__":
    main()
