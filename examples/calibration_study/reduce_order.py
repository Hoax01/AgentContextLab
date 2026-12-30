"""Minimize an observed rule-order regression without changing any rule."""
import argparse
import json
from pathlib import Path
import sys
import time
from types import SimpleNamespace
import uuid

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from agentlab import repo
from agentlab.experiment import model_identity, model_info, write_json
from examples.direct_study.run import trial


def rule_lines(text):
    lines = text.splitlines(keepends=True)
    indices = [i for i, line in enumerate(lines) if line.startswith("- ")]
    rules = [lines[i] for i in indices]
    if not rules or len(set(rules)) != len(rules):
        raise ValueError("Expected unique bullet rules")
    return lines, indices, rules


def render(template, rules):
    lines, indices, original = rule_lines(template)
    if sorted(original) != sorted(rules):
        raise ValueError("A permutation must preserve every rule")
    for index, rule in zip(indices, rules):
        lines[index] = rule
    return "".join(lines)


def closer_neighbors(order, incumbent):
    rank = {rule: index for index, rule in enumerate(incumbent)}
    for i in range(len(order) - 1):
        if rank[order[i]] > rank[order[i + 1]]:
            neighbor = order.copy()
            neighbor[i], neighbor[i + 1] = neighbor[i + 1], neighbor[i]
            yield neighbor


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--url", default="http://127.0.0.1:19003")
    parser.add_argument("--output", type=Path, default=ROOT / "studies/order-reduction")
    parser.add_argument("--seeds", type=int, nargs="+", default=[7001, 7002, 7003])
    parser.add_argument("--held-out", type=int, nargs="+", default=[8001, 8002, 8003, 8004, 8005])
    parser.add_argument("--required-losses", type=int, default=2)
    parser.add_argument("--trust-repo", action="store_true")
    args = parser.parse_args()
    if not args.trust_repo or not 1 <= args.required_losses <= len(args.seeds):
        parser.error("Trust the fixture and choose a feasible threshold")
    if not args.held_out or set(args.seeds) & set(args.held_out):
        parser.error("Use separate held-out seeds")
    source_report = json.loads(args.report.read_text(encoding="utf-8"))
    if source_report["engine"] != "qwen-direct" or source_report["status"] != "complete":
        parser.error("Use a completed direct Qwen report")
    data, base, source = repo.load_manifest(ROOT / "studies/fixtures/display-reversal/manifest.json")
    if source_report["input_sha256"] != repo.input_fingerprint(data, base, source):
        parser.error("Fixture changed since the source report")
    if model_identity(source_report["model"]) != model_identity(model_info(args.url)):
        parser.error("Model metadata changed")
    incumbent_text = source_report["instructions"]["baseline"]
    candidate_text = source_report["instructions"]["reverted"]
    incumbent = rule_lines(incumbent_text)[2]
    candidate = rule_lines(candidate_text)[2]
    if render(incumbent_text, candidate) != candidate_text:
        parser.error("The conditions must differ only by rule order")
    out = args.output.resolve() / (time.strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:8])
    out.mkdir(parents=True)
    options = SimpleNamespace(url=args.url, attempts=3, token_budget=12000, temperature=0.2)
    task = data["tasks"][0]
    log = {"source_report": str(args.report), "seeds": args.seeds, "held_out": args.held_out,
           "required_losses": args.required_losses, "evaluations": [], "status": "running"}
    counter = 0

    def evaluate(text, seeds, label):
        nonlocal counter
        results = []
        for seed in seeds:
            counter += 1
            dest = out / f"{counter:04d}-{label}-{seed}"
            record = trial(options, dest, base, source, data, task, text, seed)
            results.append({"seed": seed, "pass": record["pass"], "stop": record["stop"],
                            "trace": str(dest.relative_to(out))})
        return results

    baseline = evaluate(incumbent_text, args.seeds, "baseline")
    baseline_pass = {r["seed"] for r in baseline if r["pass"]}
    log["baseline"] = baseline

    def test(order):
        results = evaluate(render(incumbent_text, order), args.seeds, "candidate")
        losses = sum(r["seed"] in baseline_pass and not r["pass"] and r["stop"] != "model_error"
                     for r in results)
        log["evaluations"].append({"order": order, "losses": losses, "runs": results})
        write_json(out / "reduction.json", log)
        return losses >= args.required_losses

    if not test(candidate):
        log["status"] = "not_reproduced"
    else:
        current = candidate
        while True:
            for neighbor in closer_neighbors(current, incumbent):
                if test(neighbor):
                    current = neighbor
                    break
            else:
                break
        log["retained_order"] = current
        log["held_out_baseline"] = evaluate(incumbent_text, args.held_out, "held-baseline")
        log["held_out_candidate"] = evaluate(render(incumbent_text, current), args.held_out, "held-candidate")
        log["status"] = "held_out_complete"
        (out / "reduced-AGENTS.md").write_text(render(incumbent_text, current), encoding="utf-8")
    write_json(out / "reduction.json", log)
    print(out, log["status"], flush=True)


if __name__ == "__main__":
    main()
