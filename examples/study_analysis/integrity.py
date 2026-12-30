"""Audit saved workspaces for changed instructions and unexpected files."""
import argparse
import hashlib
import json
import os
from pathlib import Path


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inspect(report_path):
    report = json.loads(report_path.read_text(encoding="utf-8"))
    tasks = {task["id"]: task for task in report["tasks"]}
    findings = []
    for row in report["rows"]:
        trace_path = report_path.parent / row["trace"]
        trace = json.loads(trace_path.read_text(encoding="utf-8"))
        workspace = trace_path.parent / "workspace"
        expected = trace["initial_sha256"]
        allowed = {tasks[row["task"]]["target"]}
        if row["task"] == "alignment":
            allowed.add("src/click/_compat.py")
        instruction = workspace / "AGENTS.md"
        if not instruction.is_file() or instruction.read_text(encoding="utf-8") != report["instructions"][row["variant"]]:
            findings.append({"trace": str(trace_path), "issue": "Instructions changed or missing"})
        for parent, dirs, files in os.walk(workspace):
            dirs[:] = [d for d in dirs if d not in (".git", "__pycache__", ".pytest_cache")]
            for filename in files:
                path = Path(parent) / filename
                name = path.relative_to(workspace).as_posix()
                if name != "AGENTS.md" and name not in expected and not name.endswith(".pyc"):
                    findings.append({"trace": str(trace_path), "issue": "New file", "file": name})
        for name in expected:
            if not (workspace / name).is_file():
                findings.append({"trace": str(trace_path), "issue": "Missing source", "file": name})
            elif name not in allowed and digest(workspace / name) != expected[name]:
                findings.append({"trace": str(trace_path), "issue": "Unexpected edit", "file": name})
    return findings


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directories", nargs="+", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    paths = sorted({p.resolve() for directory in args.directories for p in directory.rglob("report.json")})
    findings = [finding for path in paths for finding in inspect(path)]
    args.output.write_text(json.dumps({"reports": len(paths), "findings": findings}, indent=2), encoding="utf-8")
    print(f"Reports {len(paths)}, findings {len(findings)}")


if __name__ == "__main__":
    main()
