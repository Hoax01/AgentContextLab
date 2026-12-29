"""Reduce a trusted repository instruction change after a paired failure."""
import argparse
import json
from pathlib import Path
import uuid

from . import repo
from .experiment import harness_fingerprint, model_info, model_identity, write_json
from reduce import minimize


def failure_signature(record, workspace):
    grade = record["grade"]
    lines = [line.strip() for line in grade.get("output", "").splitlines() if line.strip()]
    last = lines[-1] if lines else grade.get("error", "")
    last = last.replace(str(workspace), "<workspace>").replace(str(workspace).replace("\\", "/"), "<workspace>")
    return record["stop"], grade.get("ok"), grade.get("returncode"), last


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--task", required=True)
    parser.add_argument("--trial", type=int, default=0)
    parser.add_argument("--scope", help="Nested AGENTS.md path to reduce; default is root")
    parser.add_argument("--budget", type=int, default=4)
    parser.add_argument("--trust-repo", action="store_true")
    args = parser.parse_args()
    if not args.trust_repo or args.budget < 0:
        parser.error("Trusted repository execution and a nonnegative budget are required")
    report_path = args.report.resolve()
    report = json.loads(report_path.read_text(encoding="utf-8"))
    data, base, source = repo.load_manifest(args.manifest)
    if report["status"] != "complete" or report["manifest"] != data:
        parser.error("Use a completed report and its original manifest")
    if report["harness_sha256"] != harness_fingerprint():
        parser.error("Harness changed since the experiment")
    if report.get("input_sha256") != repo.input_fingerprint(data, base, source):
        parser.error("Repository inputs or local check scripts changed")
    config = report["config"]
    if model_identity(report["model_info"]) != model_identity(model_info(config["url"])):
        parser.error("Model endpoint metadata changed")
    pair = next((p for p in report["summary"]["pairs"] if p["task"] == args.task and p["trial"] == args.trial), None)
    if not pair or pair["outcome"] != "regression":
        parser.error("Selected pair is not a regression")
    task = next(t for t in data["tasks"] if t["id"] == args.task)
    scope = args.scope
    scoped = report.get("scoped_instructions", {"baseline": {}, "candidate": {}})
    if scope and (scope not in scoped["baseline"] or scope not in scoped["candidate"]):
        parser.error("Unknown scoped instruction path")
    original_row = next(r for r in report["rows"] if r["task"] == args.task and r["trial"] == args.trial
                        and r["condition"] == "candidate")
    original_path = report_path.parent / original_row["trace"]
    original = json.loads(original_path.read_text(encoding="utf-8"))
    expected = failure_signature(original, original_path.parent / "workspace")
    out = report_path.parent / (f"reduction-{args.task}-{args.trial}-" + uuid.uuid4().hex[:8])
    out.mkdir()
    probes = []
    seed = config["seed"] + args.trial

    def run(condition, text=None):
        root = out / f"probe-{len(probes)}-{condition}"
        instructions = report["instructions"][condition]
        scopes = dict(scoped[condition])
        if text is not None:
            if scope:
                scopes[scope] = text
            else:
                instructions = text
        result = repo.run_trial(config["url"], root, base, source, data, task, instructions,
                                seed, config["steps"], config["temperature"], scopes, config.get("token_budget"),
                                config.get("context_mode", "on-demand"))
        return result, root / "workspace"

    baseline, _ = run("baseline")
    probes.append({"kind": "baseline", "pass": baseline["pass"]})
    candidate, workspace = run("candidate")
    confirmed = baseline["pass"] and not candidate["pass"] and failure_signature(candidate, workspace) == expected
    probes.append({"kind": "candidate", "reproduced": confirmed})
    write_json(out / "probes.json", probes)
    if not confirmed:
        print("Original pair did not reproduce:", out)
        return
    before = scoped["baseline"][scope] if scope else report["instructions"]["baseline"]
    after = scoped["candidate"][scope] if scope else report["instructions"]["candidate"]

    def fails(text):
        result, path = run("candidate", text)
        ok = not result["pass"] and failure_signature(result, path) == expected
        probes.append({"kind": "reduction", "reproduced": ok})
        write_json(out / "probes.json", probes)
        return ok

    reduced, attempts = minimize(before, after, fails, args.budget)
    (out / "reduced-AGENTS.md").write_text(reduced, encoding="utf-8")
    write_json(out / "reduction.json", {"task": args.task, "trial": args.trial, "seed": seed,
                                        "scope": scope, "attempts": attempts,
                                        "note": "Tentative single-seed reduction. Validate independently."})
    print("Reduced instructions:", out / "reduced-AGENTS.md")


if __name__ == "__main__":
    main()
