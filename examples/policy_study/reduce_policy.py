"""Reduce ReceiptFlow wording changes while preserving the intended rules."""
import argparse
import json
from pathlib import Path
import random
import sys
import time
import uuid

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from agentlab import repo
from agentlab.experiment import model_identity, model_info, write_json
from examples.direct_study.run import trial
from examples.policy_study.make_variants import BACKGROUND, EXAMPLES, POLICY, SHORT, variants


def features(kind):
    if kind == "concise":
        return ["background", "layout", *POLICY]
    if kind == "expanded":
        return ["layout", *POLICY]
    raise ValueError("Only concise and expanded have independently reducible features")


def render(kind, enabled):
    enabled = set(enabled)
    if not enabled:
        return variants()["baseline"]
    if kind == "concise":
        title = "# ReceiptFlow\n\n"
        background = "" if "background" in enabled else BACKGROUND + "\n\n"
        layout = "" if "layout" in enabled else "## Working rules\n"
        rules = [SHORT[k] if k in enabled else v for k, v in POLICY.items()]
        return title + background + layout + "\n".join("- " + r for r in rules) + "\n"
    if kind == "expanded":
        prefix = "# ReceiptFlow\n\n" + BACKGROUND + "\n\n"
        if "layout" in enabled:
            return prefix + "\n\n".join(
                "## " + k.title() + "\n" + v + (" " + EXAMPLES[k] if k in enabled else "")
                for k, v in POLICY.items()) + "\n"
        return prefix + "## Working rules\n" + "\n".join(
            "- " + v + (" " + EXAMPLES[k] if k in enabled else "")
            for k, v in POLICY.items()) + "\n"
    raise ValueError(kind)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--task", required=True)
    parser.add_argument("--variant", choices=("concise", "expanded"), required=True)
    parser.add_argument("--seeds", nargs="+", type=int, default=[1101, 1102, 1103])
    parser.add_argument("--held-out", nargs="+", type=int, default=[2101, 2102, 2103])
    parser.add_argument("--required-losses", type=int, default=2)
    parser.add_argument("--url", default="http://127.0.0.1:19003")
    parser.add_argument("--attempts", type=int, default=3)
    parser.add_argument("--token-budget", type=int, default=12000)
    parser.add_argument("--temperature", type=float, default=0.2)
    parser.add_argument("--output", type=Path, default=ROOT / "studies/policy-reduction")
    parser.add_argument("--trust-repo", action="store_true")
    args = parser.parse_args()
    if not args.trust_repo or not 1 <= args.required_losses <= len(args.seeds):
        parser.error("Trust the fixture and choose a feasible loss threshold")
    if set(args.seeds) & set(args.held_out) or not args.held_out:
        parser.error("Held-out seeds must be separate")
    report = json.loads(args.report.read_text(encoding="utf-8"))
    if report["engine"] != "qwen-direct" or report["status"] != "complete":
        parser.error("Use a completed Qwen direct ReceiptFlow report")
    if not any(r["task"] == args.task and r["variant"] == args.variant for r in report["rows"]):
        parser.error("Task and variant must exist in the source report")
    data, base, source = repo.load_manifest(ROOT / "examples/policy_study/manifest.json")
    if report["input_sha256"] != repo.input_fingerprint(data, base, source):
        parser.error("Fixture inputs differ from the source report")
    if model_identity(report["model"]) != model_identity(model_info(args.url)):
        parser.error("Local model metadata differs from the source report")
    task = next(t for t in data["tasks"] if t["id"] == args.task)
    if report["instructions"][args.variant] != variants()[args.variant]:
        parser.error("Source instruction differs from the ReceiptFlow generator")
    all_features = features(args.variant)
    assert render(args.variant, all_features) == variants()[args.variant]
    out = args.output.resolve() / (time.strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:8])
    out.mkdir(parents=True)
    log = {"source": str(args.report), "task": args.task, "variant": args.variant,
           "seeds": args.seeds, "held_out": args.held_out, "required_losses": args.required_losses,
           "evaluations": [], "status": "running"}
    counter = 0

    def evaluate(enabled, seeds, label):
        nonlocal counter
        outcomes = []
        for seed in seeds:
            counter += 1
            dest = out / f"{counter:04d}-{label}-{seed}"
            result = trial(args, dest, base, source, data, task, render(args.variant, enabled), seed)
            outcomes.append({"seed": seed, "pass": result["pass"], "stop": result["stop"], "trace": str(dest)})
        return outcomes

    baseline = evaluate([], args.seeds, "baseline")
    baseline_pass = {r["seed"] for r in baseline if r["pass"]}

    def test(enabled):
        results = evaluate(enabled, args.seeds, "candidate")
        losses = sum(not r["pass"] and r["stop"] != "model_error" and r["seed"] in baseline_pass for r in results)
        log["evaluations"].append({"features": list(enabled), "losses": losses, "runs": results})
        write_json(out / "reduction.json", log)
        return losses >= args.required_losses

    log["baseline"] = baseline
    enabled = list(all_features)
    if not test(enabled):
        log["status"] = "not_reproduced"
    else:
        for feature in all_features:
            candidate = [f for f in enabled if f != feature]
            if candidate and test(candidate):
                enabled = candidate
        log["retained"] = enabled
        log["held_out_baseline"] = evaluate([], args.held_out, "held-baseline")
        log["held_out_candidate"] = evaluate(enabled, args.held_out, "held-candidate")
        log["status"] = "held_out_complete"
        (out / "reduced-AGENTS.md").write_text(render(args.variant, enabled), encoding="utf-8")
    write_json(out / "reduction.json", log)
    print(out, log["status"])


if __name__ == "__main__":
    main()
