"""Summarize saved behavior and observable workflow without rerunning agents."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from examples.study_analysis.audit_checks import audit


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    results = {}
    for path in sorted(args.directory.glob("*/runs/*/report.json")):
        report = json.loads(path.read_text(encoding="utf-8"))
        if report["status"] != "complete":
            raise SystemExit("Incomplete report " + str(path))
        by_variant = {}
        for row in report["rows"]:
            trace_path = path.parent / row["trace"]
            trace = json.loads(trace_path.read_text(encoding="utf-8"))
            events = trace.get("events", [])
            commands = [e["item"] for e in events if e.get("type") == "item.completed"
                        and e.get("item", {}).get("type") == "command_execution"]
            text = "\n".join(c.get("command") or "" for c in commands)
            workspace = trace_path.parent / "workspace"
            changed = []
            for name, digest in trace["initial_sha256"].items():
                file = workspace / name
                if not file.is_file() or hashlib.sha256(file.read_bytes()).hexdigest() != digest:
                    changed.append(name)
            item = by_variant.setdefault(row["variant"], {"counts": Counter(), "runs": []})
            checks = audit(events)["observed"]
            flags = {"pass": row["pass"], "fixup_command": bool(re.search(r"\bmake\s+fixup\b", text, re.I)),
                     "fix_repo_command": bool(re.search(r"\bmake\s+fix-repo\b", text, re.I)),
                     "observed_test_after_edit": checks}
            for key, value in flags.items():
                if value is True:
                    item["counts"][key] += 1
            item["counts"]["runs"] += 1
            item["runs"].append({"trial": row["trial"], "stop": row["stop"], "flags": flags,
                                 "changed_original_files": changed, "tokens": row.get("tokens")})
        results[report["tasks"][0]["id"]] = by_variant
    if not results:
        raise SystemExit("No reports found")
    args.output.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(args.output)


if __name__ == "__main__":
    main()
