"""Run matched comparisons for the multi-file tasks."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from examples.harder_study.build import CASES


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--trials", type=int, default=3)
    parser.add_argument("--model", default="gpt-6-luna")
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    results = []
    for name in CASES:
        fixture = ROOT / "studies/fixtures/harder-v1" / name
        dest = out / name
        cmd = [sys.executable, "-B", "-m", "agentlab.detector", "compare",
               "--manifest", str(fixture / "manifest.json"),
               "--old", str(fixture / "instructions/baseline.md"),
               "--new", str(fixture / "instructions/candidate.md"),
               "--engine", "codex", "--model", args.model, "--windows-sandbox", "unelevated",
               "--trials", str(args.trials), "--output", str(dest), "--trust-repo"]
        proc = subprocess.run(cmd, cwd=ROOT)
        decision = json.loads((dest / "detector.json").read_text(encoding="utf-8"))
        results.append({"case": name, "exit": proc.returncode, "verdict": decision["verdict"],
                        "tasks": decision["tasks"], "report_sha256": decision["report_sha256"]})
        (out / "summary.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    print("Summary:", out / "summary.json")


if __name__ == "__main__":
    main()
