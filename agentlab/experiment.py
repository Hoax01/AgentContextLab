"""Run paired repository-instruction experiments against a local model."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import random
import platform
from types import SimpleNamespace
import time
import urllib.request
import uuid
from . import agent, fixtures
from .reduction import minimize

ROOT = Path(__file__).resolve().parents[1]


def harness_fingerprint():
    """Hash the code that defines the experiment and its grader."""
    paths = sorted((ROOT / "agentlab").glob("*.py"))
    if (ROOT / "reduce.py").is_file():
        paths.append(ROOT / "reduce.py")
    return {str(p.relative_to(ROOT)).replace("\\", "/"): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in paths}


def write_json(path, data):
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    temp.replace(path)


def model_info(url):
    try:
        with urllib.request.urlopen(url.rstrip("/") + "/v1/models", timeout=5) as response:
            return json.load(response)
    except (OSError, ValueError):
        return {"unavailable": True}


def model_identity(info):
    """Ignore llama.cpp's per-request model-list creation timestamp."""
    if info.get("unavailable"):
        raise ValueError("Model metadata is unavailable")
    return {**info, "data": [{k: v for k, v in item.items() if k != "created"}
                             for item in info.get("data", [])]}


def trial_run(url, out, task, instructions, seed, steps, temperature, context_mode="preload", overrides=None,
              instruction_mode="system", token_budget=None):
    out.mkdir(parents=True, exist_ok=False)
    workspace = out / "workspace"
    files = fixtures.materialize(workspace, instructions, overrides)
    result = agent.run_agent(url, workspace, task, seed, steps, temperature, context_mode, instruction_mode, token_budget)
    grade = agent.grade(workspace, task, result["trace"], files)
    grade["pass"] = grade["pass"] and result["stop"] == "finish"
    record = {"task": task["id"], "seed": seed, "stop": result["stop"],
              "seconds": round(result["seconds"], 2), "grade": grade,
              "initial_sha256": {k: hashlib.sha256(v.encode()).hexdigest() for k, v in files.items()},
              "trace": result["trace"]}
    write_json(out / "trace.json", record)
    return record


def summarize(rows):
    grouped = {}
    for row in rows:
        grouped.setdefault((row["task"], row["trial"]), {})[row["condition"]] = row
    pairs = []
    for (task, trial), conditions in grouped.items():
        if set(conditions) != {"baseline", "candidate"}:
            continue
        b, c = conditions["baseline"]["pass"], conditions["candidate"]["pass"]
        if any(r.get("stop") == "model_error" for r in conditions.values()):
            label = "inconclusive"
        else:
            label = "regression" if b and not c else "improvement" if c and not b else "both_pass" if b else "both_fail"
        pairs.append({"task": task, "trial": trial, "outcome": label})
    return {"pairs": pairs, "outcomes": dict(Counter(p["outcome"] for p in pairs))}


def render(report):
    lines = ["# Repository instruction experiment", "",
             f"Model endpoint: {report['config']['url']}",
             f"Trials per task: {report['config']['trials']}", "",
             "| Condition | Passed | Runs |", "|---|---:|---:|"]
    for condition in ("baseline", "candidate"):
        subset = [r for r in report["rows"] if r["condition"] == condition]
        lines.append(f"| {condition} | {sum(r['pass'] for r in subset)} | {len(subset)} |")
    lines += ["", "## Paired outcomes", ""]
    for pair in report["summary"]["pairs"]:
        lines.append(f"- {pair['task']} trial {pair['trial']}: {pair['outcome']}")
    lines += ["", "## Interpretation", "",
              "A regression means baseline passed and candidate failed for the same task and seed.",
              "Repeated runs on the same task are correlated. These counts do not establish generalization or causality.",
              "Inspect each run's trace.json and workspace for evidence. Hidden cases are withheld from the agent."]
    if report.get("reductions"):
        lines += ["", "## Instruction reductions", ""]
        for r in report["reductions"]:
            lines.append(f"- {r['task']} trial {r['trial']}: {r['file']} (tentative)")
    return "\n".join(lines) + "\n"


def run(args):
    if getattr(args, "resume", None):
        out = Path(args.resume).resolve()
        report = json.loads((out / "report.json").read_text(encoding="utf-8"))
        if report.get("schema_version") != 2 or report.get("status") != "running":
            raise ValueError("Resume requires an incomplete version 2 report")
        if report.get("harness_sha256") != harness_fingerprint():
            raise ValueError("Harness changed since the checkpoint; start a new experiment")
        args = SimpleNamespace(**report["config"])
        if model_identity(model_info(args.url)) != model_identity(report["model_info"]):
            raise ValueError("Model endpoint metadata changed; start a new experiment")
        tasks, conditions = report["tasks"], report["instructions"]
    else:
        suite = {"docs": fixtures.TASKS, "verification": fixtures.VERIFY_TASKS, "policy": fixtures.POLICY_TASKS}[args.suite]
        tasks = [t for t in suite if not args.task or t["id"] in args.task]
        prefix = {"docs": "v2", "verification": "verify", "policy": "policy"}[args.suite]
        default_base = ROOT / f"{prefix}-baseline.md"
        default_candidate = ROOT / f"{prefix}-candidate.md"
        conditions = {"baseline": Path(args.baseline or default_base).read_text(encoding="utf-8-sig"),
                      "candidate": Path(args.candidate or default_candidate).read_text(encoding="utf-8-sig")}
        run_id = time.strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:8]
        out = Path(args.output).resolve() / run_id
        out.mkdir(parents=True, exist_ok=False)
        config = {k: getattr(args, k) for k in ("url", "trials", "seed", "steps", "temperature", "reduction_budget", "context_mode", "suite")}
        config["instruction_mode"] = getattr(args, "instruction_mode", "system")
        config["token_budget"] = getattr(args, "token_budget", None)
        report = {"schema_version": 2, "status": "running", "config": config,
                  "harness_sha256": harness_fingerprint(), "python": platform.python_version(),
                  "model_info": model_info(args.url), "instructions": conditions,
                  "tasks": tasks, "rows": [], "reductions": [], "summary": {}}
    write_json(out / "report.json", report)
    for trial in range(args.trials):
        seed = args.seed + trial
        for task in tasks:
            order = list(conditions)
            random.Random(seed + sum(map(ord, task["id"]))).shuffle(order)
            for condition in order:
                if any(r["task"] == task["id"] and r["trial"] == trial and r["condition"] == condition
                       for r in report["rows"]):
                    continue
                dest = out / f"{task['id']}-{trial}-{condition}"
                if dest.exists():
                    dest = out / f"{dest.name}-retry-{uuid.uuid4().hex[:8]}"
                result = trial_run(args.url, dest, task, conditions[condition], seed, args.steps, args.temperature,
                                   args.context_mode, instruction_mode=getattr(args, "instruction_mode", "system"),
                                   token_budget=getattr(args, "token_budget", None))
                row = {"task": task["id"], "trial": trial, "condition": condition,
                       "pass": result["grade"]["pass"], "stop": result["stop"],
                       "seconds": result["seconds"], "grade": result["grade"],
                       "trace": str(dest.relative_to(out) / "trace.json")}
                report["rows"].append(row)
                report["summary"] = summarize(report["rows"])
                write_json(out / "report.json", report)
                print(task["id"], trial, condition, "PASS" if row["pass"] else "FAIL", result["stop"], flush=True)
    if args.reduction_budget:
        for pair in report["summary"]["pairs"]:
            if pair["outcome"] != "regression":
                continue
            if any(r["task"] == pair["task"] and r["trial"] == pair["trial"] for r in report["reductions"]):
                continue
            task = next(t for t in tasks if t["id"] == pair["task"])
            trial, seed = pair["trial"], args.seed + pair["trial"]
            counter = 0
            def fails(instructions):
                nonlocal counter
                dest = out / f"probe-{task['id']}-{trial}-{counter}"
                if dest.exists():
                    dest = out / f"{dest.name}-retry-{uuid.uuid4().hex[:8]}"
                counter += 1
                result = trial_run(args.url, dest, task, instructions, seed, args.steps, args.temperature,
                                   args.context_mode, instruction_mode=getattr(args, "instruction_mode", "system"),
                                   token_budget=getattr(args, "token_budget", None))
                g = result["grade"]
                # Match the same failure signature as the original candidate.
                original = next(r for r in report["rows"] if r["task"] == task["id"] and
                                r["trial"] == trial and r["condition"] == "candidate")
                signature = lambda x: tuple(x[k] for k in ("public_ok", "hidden_ok", "docs_ok", "preserved", "check_ok"))
                return result["stop"] == original["stop"] and signature(g) == signature(original["grade"])
            reduced, attempts = minimize(conditions["baseline"], conditions["candidate"], fails, args.reduction_budget)
            name = f"reduced-{task['id']}-{trial}.md"
            (out / name).write_text(reduced, encoding="utf-8")
            report["reductions"].append({"task": task["id"], "trial": trial, "file": name, "attempts": attempts})
            write_json(out / "report.json", report)
    report["status"] = "complete"
    write_json(out / "report.json", report)
    (out / "report.md").write_text(render(report), encoding="utf-8")
    print("Report:", out / "report.md", flush=True)
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:19003")
    parser.add_argument("--baseline")
    parser.add_argument("--candidate")
    parser.add_argument("--suite", choices=("docs", "verification", "policy"), default="docs")
    parser.add_argument("--output", default=str(ROOT / "experiments"))
    parser.add_argument("--resume", help="Resume an incomplete report directory using its saved configuration")
    parser.add_argument("--task", action="append", choices=[t["id"] for t in fixtures.TASKS])
    parser.add_argument("--trials", type=int, default=1)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--steps", type=int, default=8)
    parser.add_argument("--temperature", type=float, default=0.2)
    parser.add_argument("--context-mode", choices=("preload", "on-demand"), default="preload")
    parser.add_argument("--instruction-mode", choices=("system", "tool"), default="system")
    parser.add_argument("--token-budget", type=int, help="Maximum total prompt and completion tokens per run")
    parser.add_argument("--reduction-budget", type=int, default=0)
    args = parser.parse_args()
    if args.trials < 1 or args.steps < 1 or args.reduction_budget < 0 or not 0 <= args.temperature <= 2:
        parser.error("Invalid trials, steps, reduction budget or temperature")
    if args.suite == "policy" and args.task and "order_total" in args.task:
        parser.error("order_total is not in the policy suite")
    if args.token_budget is not None and args.token_budget < 1:
        parser.error("Token budget must be positive")
    run(args)


if __name__ == "__main__":
    main()
