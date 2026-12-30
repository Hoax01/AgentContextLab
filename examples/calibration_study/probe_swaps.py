"""Test every single pairwise rule swap on the selected calibration case."""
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
from examples.calibration_study.reduce_order import render, rule_lines
from examples.direct_study.run import trial


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--url", default="http://127.0.0.1:19003")
    parser.add_argument("--seeds", nargs="+", type=int, default=[9001, 9002, 9003])
    parser.add_argument("--held-out", nargs="+", type=int, default=[10001, 10002, 10003, 10004, 10005])
    parser.add_argument("--output", type=Path, default=ROOT / "studies/order-swaps")
    parser.add_argument("--trust-repo", action="store_true")
    args = parser.parse_args()
    if not args.trust_repo or not args.seeds or not args.held_out or set(args.seeds) & set(args.held_out):
        parser.error("Trust the fixture and use disjoint nonempty seed sets")
    report = json.loads(args.report.read_text(encoding="utf-8"))
    data, base, source = repo.load_manifest(ROOT / "studies/fixtures/display-reversal/manifest.json")
    if (report["status"] != "complete" or report["engine"] != "qwen-direct"
            or report["input_sha256"] != repo.input_fingerprint(data, base, source)
            or model_identity(report["model"]) != model_identity(model_info(args.url))):
        parser.error("Use a matching completed direct-Qwen reversal report")
    text = report["instructions"]["baseline"]
    rules = rule_lines(text)[2]
    out = args.output.resolve() / (time.strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:8])
    out.mkdir(parents=True)
    options = SimpleNamespace(url=args.url, attempts=3, token_budget=12000, temperature=0.2)
    task = data["tasks"][0]
    log = {"source_report": str(args.report), "seeds": args.seeds, "held_out": args.held_out,
           "swaps": [], "status": "running"}
    count = 0

    def evaluate(instructions, seeds, label):
        nonlocal count
        results = []
        for seed in seeds:
            count += 1
            dest = out / f"{count:04d}-{label}-{seed}"
            record = trial(options, dest, base, source, data, task, instructions, seed)
            results.append({"seed": seed, "pass": record["pass"], "stop": record["stop"],
                            "trace": str(dest.relative_to(out))})
        return results

    log["baseline"] = evaluate(text, args.seeds, "baseline")
    baseline_pass = {r["seed"] for r in log["baseline"] if r["pass"]}
    for i in range(len(rules)):
        for j in range(i + 1, len(rules)):
            order = rules.copy()
            order[i], order[j] = order[j], order[i]
            runs = evaluate(render(text, order), args.seeds, f"swap-{i}-{j}")
            losses = sum(r["seed"] in baseline_pass and not r["pass"] and r["stop"] != "model_error"
                         for r in runs)
            log["swaps"].append({"positions": [i, j], "losses": losses, "runs": runs})
            write_json(out / "swaps.json", log)
    eligible = [s for s in log["swaps"] if s["losses"] >= (len(args.seeds) // 2 + 1)]
    if eligible:
        best = min(eligible, key=lambda s: (s["positions"][1] - s["positions"][0], -s["losses"], s["positions"]))
        order = rules.copy()
        i, j = best["positions"]
        order[i], order[j] = order[j], order[i]
        log["selected"] = best["positions"]
        log["held_out_baseline"] = evaluate(text, args.held_out, "held-baseline")
        log["held_out_candidate"] = evaluate(render(text, order), args.held_out, "held-candidate")
        (out / "swapped-AGENTS.md").write_text(render(text, order), encoding="utf-8")
    log["status"] = "complete"
    write_json(out / "swaps.json", log)
    print(out, flush=True)


if __name__ == "__main__":
    main()
