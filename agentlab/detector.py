"""Compare coding-agent outcomes under two versions of repository instructions."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
INFRA = {"agent_error", "model_error"}


def analyze(report, old="baseline", new="candidate", control="aa", minimum=2):
    """Evaluate paired outcomes. A repeated loss is evidence, not proof of causality."""
    if minimum < 2 or len({old, new, control}) != 3:
        raise ValueError("Use three distinct variants and a minimum of at least two")
    hashes = report.get("instruction_sha256", {})
    if not hashes.get(old) or hashes.get(old) != hashes.get(control):
        raise ValueError("The A/A control must have the same instruction hash as the baseline")
    variants = {old, new, control}
    rows = {}
    for row in report["rows"]:
        if row["variant"] not in variants:
            continue
        key = (row["task"], row["trial"], row["variant"])
        if key in rows:
            raise ValueError("Duplicate result: " + str(key))
        rows[key] = row
    tasks = [t["id"] for t in report["tasks"]]
    trials = range(report["config"]["trials"])
    findings = []
    incomplete = report.get("status") != "complete"
    for task in tasks:
        counts = Counter()
        pairs = []
        for trial in trials:
            group = [rows.get((task, trial, v)) for v in (old, control, new)]
            if any(r is None or r["stop"] in INFRA for r in group):
                counts["inconclusive"] += 1
                incomplete = True
                continue
            a, aa, b = [bool(r["pass"]) for r in group]
            counts["baseline_pass" if a else "baseline_fail"] += 1
            counts["control_disagreement"] += a != aa
            outcome = "loss" if a and not b else "gain" if b and not a else "both_pass" if a else "both_fail"
            counts[outcome] += 1
            pairs.append({"trial": trial, "baseline": a, "control": aa, "candidate": b, "outcome": outcome})
        repeated = counts["loss"] >= minimum and counts["control_disagreement"] == 0
        findings.append({"task": task, "counts": dict(counts), "pairs": pairs, "repeated_loss": repeated})
    if incomplete or not findings:
        verdict = "inconclusive"
    elif any(f["repeated_loss"] for f in findings):
        verdict = "regression_signal"
    elif any(f["counts"].get("loss", 0) or f["counts"].get("control_disagreement", 0)
             or f["counts"].get("baseline_fail", 0) for f in findings):
        verdict = "review"
    else:
        verdict = "no_regression_observed"
    return {"verdict": verdict, "minimum_losses": minimum, "variants": {"old": old, "new": new, "control": control},
            "tasks": findings}


def write_result(report_path, destination, old, new, control, minimum):
    raw = report_path.read_bytes()
    result = analyze(json.loads(raw), old, new, control, minimum)
    result["report_sha256"] = hashlib.sha256(raw).hexdigest()
    result["report"] = str(report_path.resolve())
    destination.mkdir(parents=True, exist_ok=True)
    (destination / "detector.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    lines = ["# Instruction regression report", "", "Verdict: **" + result["verdict"] + "**", "",
             "| Task | Baseline pass | Loss | Gain | A/A disagreement | Inconclusive | Repeated loss |",
             "|---|---:|---:|---:|---:|---:|---|"]
    for f in result["tasks"]:
        c = f["counts"]
        lines.append(f"| {f['task']} | {c.get('baseline_pass', 0)} | {c.get('loss', 0)} | "
                     f"{c.get('gain', 0)} | {c.get('control_disagreement', 0)} | "
                     f"{c.get('inconclusive', 0)} | {f['repeated_loss']} |")
    lines += ["", "A repeated loss with a stable A/A control is a signal for review. "
              "The result depends on the supplied tasks and graders. Small samples cannot establish safety.", ""]
    (destination / "detector.md").write_text("\n".join(lines), encoding="utf-8")
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    compare = sub.add_parser("compare", help="Run a trusted task suite under old, new and A/A instructions")
    compare.add_argument("--manifest", type=Path, required=True)
    compare.add_argument("--old", type=Path, required=True)
    compare.add_argument("--new", type=Path, required=True)
    compare.add_argument("--output", type=Path, required=True, help="New directory for all evidence")
    compare.add_argument("--engine", choices=("codex", "qwen"), default="codex")
    compare.add_argument("--model")
    compare.add_argument("--windows-sandbox", choices=("unelevated", "elevated"))
    compare.add_argument("--task", action="append")
    compare.add_argument("--trials", type=int, default=2)
    compare.add_argument("--seed", type=int, default=7100)
    compare.add_argument("--url", default="http://127.0.0.1:19003")
    compare.add_argument("--trust-repo", action="store_true")
    replay = sub.add_parser("analyze", help="Analyze an existing study report")
    replay.add_argument("report", type=Path)
    replay.add_argument("--output", type=Path, required=True)
    replay.add_argument("--old", default="baseline")
    replay.add_argument("--new", default="candidate")
    replay.add_argument("--control", default="aa")
    for p in (compare, replay):
        p.add_argument("--minimum-losses", type=int, default=2)
    args = parser.parse_args(argv)
    if args.minimum_losses < 2:
        parser.error("--minimum-losses must be at least 2")
    if args.command == "compare":
        if not args.trust_repo:
            parser.error("Pass --trust-repo to execute repository checks and agent edits")
        if args.trials < 2:
            parser.error("Use at least two trials")
        for path in (args.old, args.new, args.manifest):
            if not path.is_file():
                parser.error("Missing file " + str(path))
        output = args.output.resolve()
        output.mkdir(parents=True, exist_ok=False)
        cmd = [sys.executable, "-B", "-m", "agentlab.study", "--trust-repo", "--engine", args.engine,
               "--manifest", str(args.manifest.resolve()), "--output", str(output / "runs"),
               "--variants", "baseline", "aa", "candidate", "--trials", str(args.trials),
               "--seed", str(args.seed), "--url", args.url,
               "--instruction-file", "baseline", str(args.old.resolve()),
               "--instruction-file", "aa", str(args.old.resolve()),
               "--instruction-file", "candidate", str(args.new.resolve())]
        if args.model:
            cmd += ["--model", args.model]
        if args.windows_sandbox:
            cmd += ["--windows-sandbox", args.windows_sandbox]
        for task in args.task or []:
            cmd += ["--task", task]
        proc = subprocess.run(cmd, cwd=ROOT, check=False)
        reports = list((output / "runs").glob("*/report.json"))
        if len(reports) != 1:
            raise SystemExit("Study did not produce exactly one report")
        result = write_result(reports[0], output, "baseline", "candidate", "aa", args.minimum_losses)
        if proc.returncode and result["verdict"] != "inconclusive":
            raise SystemExit("Study failed; inspect the saved report")
    else:
        result = write_result(args.report, args.output, args.old, args.new, args.control, args.minimum_losses)
    print(result["verdict"])
    return 0 if result["verdict"] == "no_regression_observed" else 1 if result["verdict"] == "regression_signal" else 2


if __name__ == "__main__":
    sys.exit(main())
