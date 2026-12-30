"""Run paired detector comparisons on historical instruction changes."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from examples.detector_history.build import CASES


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--model", default="gpt-6-luna")
    parser.add_argument("--case", action="append", choices=tuple(CASES))
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    results = []
    for name in args.case or CASES:
        fixture = ROOT / "studies/fixtures/history-v5" / name
        dest = out / name
        cmd = [sys.executable, "-B", "-m", "agentlab.detector", "compare",
               "--manifest", str(fixture / "manifest.json"),
               "--old", str(fixture / "instructions/baseline.md"),
               "--new", str(fixture / "instructions/candidate.md"),
               "--engine", "codex", "--model", args.model, "--windows-sandbox", "unelevated",
               "--trials", "2", "--output", str(dest), "--trust-repo"]
        proc = subprocess.run(cmd, cwd=ROOT)
        decision = json.loads((dest / "detector.json").read_text(encoding="utf-8"))
        results.append({"case": name, "commit": CASES[name]["commit"], "exit": proc.returncode,
                        "verdict": decision["verdict"], "tasks": decision["tasks"]})
        (out / "summary.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    print("Summary:", out / "summary.json")


if __name__ == "__main__":
    main()
