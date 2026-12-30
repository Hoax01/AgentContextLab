"""Regrade saved responses after the indentation-normalization fix.

Run only after the study runner has stopped. Raw model responses are unchanged.
"""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from agentlab import repo
from agentlab.study import edit_body
from examples.scale_study.run import normalize_response


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--models", nargs="+", required=True)
    args = parser.parse_args()
    data, base, source = repo.load_manifest(ROOT / "examples/policy_study/manifest.json")
    tasks = {task["id"]: task for task in data["tasks"]}
    for report_path in sorted(args.directory.resolve().glob("*/report.json")):
        if report_path.parent.name not in args.models:
            continue
        report = json.loads(report_path.read_text(encoding="utf-8"))
        if report["status"] != "complete":
            raise SystemExit("Refusing to regrade incomplete study: " + str(report_path))
        backup = report_path.with_name("report-before-normalization.json")
        if not backup.exists():
            backup.write_bytes(report_path.read_bytes())
        for row in report["rows"]:
            task = tasks[row["task"]]
            run = report_path.parent / f"{row['task']}-{row['trial']}-{row['condition']}"
            trace_path = run / "trace.json"
            trace = json.loads(trace_path.read_text(encoding="utf-8"))
            if row["stop"] == "model_error":
                continue
            target = repo.inside(run / "workspace", task["target"])
            target.write_bytes(repo.inside(source, task["target"]).read_bytes())
            trace.pop("grade", None)
            trace.pop("error", None)
            row.update(stop="invalid_edit", **{"pass": False})
            try:
                try:
                    edit_body(target, task["symbol"], normalize_response(trace["raw"]))
                except ValueError as exc:
                    if str(exc) != "The proposed body makes no change":
                        raise
                grade = repo.command(task["grade"], base, run / "workspace", 30)
                row.update(stop="finish", **{"pass": grade["ok"]})
                trace["grade"] = grade
            except (SyntaxError, ValueError, TypeError, OSError) as exc:
                trace["error"] = str(exc)[:500]
            trace["grading_revision"] = "dedent-before-strip"
            trace_path.write_text(json.dumps(trace, indent=2), encoding="utf-8")
        report["grading_revision"] = "dedent-before-strip"
        report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(report["model"], sum(r["pass"] for r in report["rows"]), "/", len(report["rows"]))


if __name__ == "__main__":
    main()
