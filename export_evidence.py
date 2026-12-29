"""Export a compact, path-redacted paired case for review."""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def scrub(value, run_dir):
    if isinstance(value, str):
        for path, label in ((run_dir, "<run>"), (ROOT, "<project>")):
            value = value.replace(str(path), label).replace(path.as_posix(), label)
        return value
    if isinstance(value, list):
        return [scrub(v, run_dir) for v in value]
    if isinstance(value, dict):
        return {k: scrub(v, run_dir) for k, v in value.items()}
    return value


def export(path, task, trial):
    path = path.resolve()
    report = json.loads(path.read_text(encoding="utf-8"))
    if report["status"] != "complete":
        raise ValueError("Export requires a completed report")
    rows = [r for r in report["rows"] if r["task"] == task and r["trial"] == trial]
    if {r["condition"] for r in rows} != {"baseline", "candidate"}:
        raise ValueError("A complete pair is required")
    evidence = {}
    for row in rows:
        trace = (path.parent / row["trace"]).resolve()
        if not trace.is_relative_to(path.parent):
            raise ValueError("Trace path escapes report directory")
        record = json.loads(trace.read_text(encoding="utf-8"))
        evidence[row["condition"]] = scrub(record, path.parent)
    config = {k: v for k, v in report["config"].items() if k != "url"}
    return {"source_run": path.parent.name, "task": task, "trial": trial,
            "config": config, "instructions": report["instructions"],
            "harness_sha256": report.get("harness_sha256"), "conditions": evidence,
            "note": "Synthetic fixture. Review exported content before sharing."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("--task", required=True)
    parser.add_argument("--trial", type=int, default=0)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = export(args.report, args.task, args.trial)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(args.output.resolve())


if __name__ == "__main__":
    main()
