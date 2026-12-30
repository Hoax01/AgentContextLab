"""Regrade saved historical workspaces without rerunning agents."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from agentlab import repo
from agentlab.detector import analyze
from examples.detector_history.build import CASES


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sdk-run", type=Path, required=True)
    parser.add_argument("--transformers-run", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    results = []
    for name, case in CASES.items():
        run = args.sdk_run if case["repo"] == "modelcontextprotocol/python-sdk" else args.transformers_run
        paths = list((run / name / "runs").glob("*/report.json"))
        if len(paths) != 1:
            raise SystemExit("Expected one report for " + name)
        path = paths[0].resolve()
        raw = path.read_bytes()
        report = json.loads(raw)
        data, base, _ = repo.load_manifest(ROOT / "studies/fixtures/history-v5" / name / "manifest.json")
        rows = []
        for row in report["rows"]:
            workspace = (path.parent / row["trace"]).parent / "workspace"
            grade = repo.command(data["tasks"][0]["grade"], base, workspace, 30)
            rows.append({**row, "pass": row["stop"] == "finish" and grade["ok"]})
        decision = analyze({**report, "rows": rows})
        results.append({"case": name, "commit": case["commit"],
                        "original_report_sha256": hashlib.sha256(raw).hexdigest(),
                        "checker_sha256": hashlib.sha256((base / "check.py").read_bytes()).hexdigest(),
                        "original_passes": [r["pass"] for r in report["rows"]],
                        "regraded_passes": [r["pass"] for r in rows],
                        "verdict": decision["verdict"], "tasks": decision["tasks"]})
    args.output.write_text(json.dumps(results, indent=2), encoding="utf-8")
    for result in results:
        print(result["case"], result["verdict"], result["tasks"][0]["counts"])


if __name__ == "__main__":
    main()
