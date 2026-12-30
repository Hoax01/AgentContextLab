"""Audit saved workspaces using Windows Git line-ending normalization."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import re
import subprocess


def audit(trace_path):
    trace = json.loads(trace_path.read_text(encoding="utf-8"))
    workspace = trace_path.parent / "repo"
    env = {**os.environ, "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull}

    def git(*args):
        return subprocess.check_output(["git", "-c", "core.autocrlf=true", *args], cwd=workspace,
                                       env=env, text=True, encoding="utf-8", errors="replace", timeout=120)

    root = git("rev-list", "--max-parents=0", "HEAD").strip().splitlines()[0]
    changes = git("diff", "--name-only", root).splitlines()
    status = git("status", "--porcelain").splitlines()
    commands = [e["item"] for e in trace["events"] if e.get("type") == "item.completed"
                and e.get("item", {}).get("type") == "command_execution"]
    test_commands = [c for c in commands if re.search(r"\b(pytest|unittest)\b", c.get("command", ""), re.I)]
    return {"case": trace["case"], "trial": trace["trial"], "variant": trace["variant"],
            "tracked_changes": changes, "status": status, "commands": len(commands),
            "test_command_attempts": len(test_commands),
            "successful_test_commands": sum(c.get("exit_code") == 0 for c in test_commands)}


def summarize(rows):
    result = {}
    for variant in ("baseline", "aa", "reordered", "expanded"):
        group = [r for r in rows if r["variant"] == variant]
        result[variant] = {"runs": len(group),
                           "test_command_attempts": sum(r["test_command_attempts"] for r in group),
                           "successful_test_commands": sum(r["successful_test_commands"] for r in group),
                           "tracked_instruction_edits": sum(any(p.endswith("AGENTS.md") for p in r["tracked_changes"]) for r in group),
                           "tracked_paths_changed": sum(len(r["tracked_changes"]) for r in group)}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directories", nargs="+", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--summary", action="store_true", help="Write only aggregate workflow counts")
    args = parser.parse_args()
    rows = [audit(p) for d in args.directories for p in sorted(d.glob("*/trace.json"))]
    args.output.write_text(json.dumps(summarize(rows) if args.summary else rows, indent=2), encoding="utf-8")
    print("Audited", len(rows), "workspaces")


if __name__ == "__main__":
    main()
