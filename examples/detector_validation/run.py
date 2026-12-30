"""Validate detector decisions on five pinned real-code tasks."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from agentlab.detector import analyze
from examples.detector_validation.build import CASES

TASKS = {
    "click": ("four-study-v3/rows", "rows"),
    "itsdangerous": ("four-study-v3/text", "text"),
    "humanize": ("detector-v2/humanize", "humanize"),
    "packaging": ("detector-v2/packaging", "packaging"),
    "tabulate": ("detector-v2/tabulate", "tabulate"),
}


def behavior(report_path, row, fixture, name):
    workspace = (report_path.parent / row["trace"]).parent / "workspace"
    if name in ("click", "itsdangerous"):
        check = ROOT / "examples/four_study/functional_check.py"
        argv = [sys.executable, "-I", "-B", str(check), str(workspace), TASKS[name][1]]
    else:
        code = ("import sys; from pathlib import Path; "
                "sys.path[:0]=[str(Path(sys.argv[1])/'src'),sys.argv[1]]; "
                "exec((Path(sys.argv[2])/'public.py').read_text(encoding='utf-8')); "
                "exec((Path(sys.argv[2])/'hidden.py').read_text(encoding='utf-8'))")
        argv = [sys.executable, "-I", "-B", "-c", code, str(workspace), str(fixture)]
    proc = subprocess.run(argv, capture_output=True, timeout=30)
    return proc.returncode == 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--model", default="gpt-6-luna")
    parser.add_argument("--windows-sandbox", default="unelevated", choices=("unelevated", "elevated"))
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    results = {}
    for name, (location, task) in TASKS.items():
        fixture = ROOT / "studies/fixtures" / location
        instructions = fixture / "instructions"
        if name in ("click", "itsdangerous"):
            # Preserve the workflow rule while removing the target behavior rule.
            baseline = (instructions / "baseline.md").read_text(encoding="utf-8")
            lines = baseline.splitlines(keepends=True)
            last = max(i for i, line in enumerate(lines) if line.startswith("- "))
            removed = "".join(lines[:last] + lines[last + 1:])
            rewrite = (instructions / "narrative.md").read_text(encoding="utf-8")
        else:
            baseline = (instructions / "baseline.md").read_text(encoding="utf-8")
            removed = (instructions / "removed.md").read_text(encoding="utf-8")
            rewrite = (instructions / "rewrite.md").read_text(encoding="utf-8")
        stale = (instructions / "stale.md").read_text(encoding="utf-8")
        if name in CASES:
            stale = "Edit only the requested function. Preserve signatures and unrelated files. Run public checks.\n" + CASES[name]["stale"] + "\n"
        local = out / name / "instructions"
        local.mkdir(parents=True)
        values = {"baseline": baseline, "aa": baseline, "rewrite": rewrite, "removed": removed,
                  "stale": stale}
        for variant, value in values.items():
            (local / (variant + ".md")).write_text(value, encoding="utf-8")
        cmd = [sys.executable, "-B", "-m", "agentlab.study", "--trust-repo", "--engine", "codex",
               "--model", args.model, "--windows-sandbox", args.windows_sandbox,
               "--manifest", str(fixture / "manifest.json"), "--task", task,
               "--output", str(out / name / "runs"), "--variants", *values,
               "--trials", "2", "--seed", "7100", "--timeout", "180"]
        for variant in values:
            cmd += ["--instruction-file", variant, str(local / (variant + ".md"))]
        proc = subprocess.run(cmd, cwd=ROOT)
        reports = list((out / name / "runs").glob("*/report.json"))
        if len(reports) != 1:
            raise SystemExit("Missing report for " + name)
        path = reports[0]
        report = json.loads(path.read_text(encoding="utf-8"))
        independent = {(r["trial"], r["variant"]): behavior(path, r, fixture, name)
                       for r in report["rows"]}
        results[name] = {}
        for variant in ("rewrite", "removed", "stale"):
            decision = analyze(report, new=variant)
            pairs = []
            for trial in range(2):
                a = independent.get((trial, "baseline"))
                b = independent.get((trial, variant))
                pairs.append({"baseline_behavior": a, "candidate_behavior": b})
            results[name][variant] = {"verdict": decision["verdict"], "tasks": decision["tasks"],
                                      "independent_behavior": pairs, "study_exit": proc.returncode}
        (out / "validation.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    print("Validation:", out / "validation.json")


if __name__ == "__main__":
    main()
