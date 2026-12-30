"""Regrade saved workspaces for behavior, separately from preservation checks."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
CHECK = Path(__file__).with_name("functional_check.py")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--include-matched", action="store_true")
    args = parser.parse_args()
    records = []
    engines = ("codex", "qwen", "codex-direct") if args.include_matched else ("codex", "qwen")
    for engine in engines:
        for path in sorted((ROOT / "studies" / ("four-" + engine + "-v3")).rglob("report.json")):
            report = json.loads(path.read_text(encoding="utf-8"))
            if report["status"] != "complete":
                raise SystemExit("Incomplete report " + str(path))
            for row in report["rows"]:
                workspace = (path.parent / row["trace"]).parent / "workspace"
                trace = json.loads((path.parent / row["trace"]).read_text(encoding="utf-8"))
                allowed = {next(t["target"] for t in report["tasks"] if t["id"] == row["task"])}
                if row["task"] == "alignment":
                    allowed.add("src/click/_compat.py")
                changed = []
                for name, digest in trace["initial_sha256"].items():
                    file = workspace / name
                    if name not in allowed and (not file.is_file() or hashlib.sha256(file.read_bytes()).hexdigest() != digest):
                        changed.append(name)
                proc = subprocess.run([sys.executable, "-I", "-B", str(CHECK), str(workspace), row["task"]],
                                      capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30)
                records.append({"engine": engine, "task": row["task"], "trial": row["trial"],
                                "variant": row["variant"], "composite_pass": row["pass"], "stop": row["stop"],
                                "behavior_pass": proc.returncode == 0, "other_changed_files": changed,
                                "report": path.relative_to(ROOT).as_posix(), "trace": row["trace"]})
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(records, indent=2), encoding="utf-8")
    print(args.output, len(records))


if __name__ == "__main__":
    main()
