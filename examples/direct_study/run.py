"""Study local Qwen with a constrained Python function-edit interface."""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import random
import re
import sys
import time
import urllib.request
import uuid

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from agentlab import repo
from agentlab.budget import prompt_tokens
from agentlab.experiment import harness_fingerprint, model_info, write_json
from agentlab.study import edit_body, excerpt

SYSTEM = """You are editing a Python function in a repository. Follow the repository instructions.
Return only the corrected Python function body, with no markdown or explanation.
Keep the existing function signature. The caller will insert your body into the function."""
VARIANTS = ["baseline", "aa", "reordered", "concise", "minimal", "narrative", "expanded"]


def generate(url, messages, seed, temperature, max_tokens):
    payload = {"messages": messages, "seed": seed, "temperature": temperature, "max_tokens": max_tokens}
    request = urllib.request.Request(url.rstrip("/") + "/v1/chat/completions",
                                     data=json.dumps(payload).encode(),
                                     headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=180) as response:
        data = json.load(response)
    return data["choices"][0]["message"]["content"], data["usage"]


def clean(raw):
    raw = raw.strip()
    if raw.startswith("```"):
        match = re.fullmatch(r"```(?:python|py)?\s*\n(.*?)\n```", raw, re.S)
        if not match:
            raise ValueError("Incomplete code fence")
        raw = match.group(1)
    return raw


def trial(args, out, base, source, data, task, instructions, seed):
    out.mkdir(parents=True)
    workspace = out / "workspace"
    hashes = repo.materialize(workspace, base, source, data, instructions)
    target = repo.inside(workspace, task["target"])
    snippet = excerpt(target, task["symbol"])
    messages = [{"role": "system", "content": SYSTEM + "\nRepository instructions\n" + instructions},
                {"role": "user", "content": task["request"] + "\nCurrent function\n" + snippet}]
    trace, used, stop = [], 0, "attempt_limit"
    started = time.monotonic()
    for attempt in range(args.attempts):
        try:
            available = args.token_budget - used - prompt_tokens(args.url, messages) - 8
            if available < 1:
                stop = "token_budget"
                break
            raw, usage = generate(args.url, messages, seed + attempt, args.temperature, min(700, available))
            used += usage["total_tokens"]
            if used > args.token_budget:
                stop = "token_budget"
                break
        except (OSError, ValueError, KeyError) as exc:
            trace.append({"error": str(exc)[:500]})
            stop = "model_error"
            break
        result = {}
        try:
            body = clean(raw)
            ast.parse(body)
            try:
                result.update(edit_body(target, task["symbol"], body))
            except ValueError as exc:
                if str(exc) != "The proposed body makes no change":
                    raise
                result["unchanged"] = True
            result["check"] = repo.command(task["check"], base, workspace, 30)
        except (ValueError, SyntaxError, TypeError, OSError) as exc:
            result["error"] = str(exc)[:300]
        trace.append({"attempt": attempt, "raw": raw, "usage": usage, "result": result})
        if result.get("check", {}).get("ok"):
            stop = "finish"
            break
        messages.extend([{"role": "assistant", "content": raw},
                         {"role": "user", "content": "Public validation failed. Return the corrected body.\n"
                          + json.dumps(result)[:1800]}])
    grade = repo.command(task["grade"], base, workspace, 30)
    record = {"stop": stop, "pass": stop == "finish" and grade["ok"], "grade": grade,
              "verification_observed": stop == "finish", "tokens": used,
              "seconds": round(time.monotonic() - started, 2), "initial_sha256": hashes, "trace": trace}
    write_json(out / "trace.json", record)
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=ROOT / "examples/policy_study/manifest.json")
    parser.add_argument("--output", type=Path, default=ROOT / "studies/direct")
    parser.add_argument("--url", default="http://127.0.0.1:19003")
    parser.add_argument("--variants", nargs="+", default=VARIANTS)
    parser.add_argument("--task", action="append")
    parser.add_argument("--trials", type=int, default=2)
    parser.add_argument("--attempts", type=int, default=3)
    parser.add_argument("--token-budget", type=int, default=12000)
    parser.add_argument("--temperature", type=float, default=0.2)
    parser.add_argument("--seed", type=int, default=800)
    parser.add_argument("--trust-repo", action="store_true")
    args = parser.parse_args()
    if not args.trust_repo or min(args.trials, args.attempts, args.token_budget) < 1:
        parser.error("Trusted fixture and positive limits required")
    if "baseline" not in args.variants or len(set(args.variants)) != len(args.variants):
        parser.error("Include baseline and use unique variants")
    data, base, source = repo.load_manifest(args.manifest)
    variants = {v: repo.inside(base, "instructions/" + v + ".md").read_text(encoding="utf-8")
                for v in args.variants}
    tasks = [t for t in data["tasks"] if not args.task or t["id"] in args.task]
    if not tasks or (args.task and set(args.task) - {t["id"] for t in tasks}):
        parser.error("Unknown task")
    out = args.output.resolve() / (time.strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:8])
    out.mkdir(parents=True)
    report = {"status": "running", "engine": "qwen-direct", "model": model_info(args.url),
              "instructions": variants, "config": vars(args).copy(),
              "instruction_sha256": {k: hashlib.sha256(v.encode()).hexdigest() for k, v in variants.items()},
              "input_sha256": repo.input_fingerprint(data, base, source),
              "harness_sha256": harness_fingerprint(),
              "direct_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "tasks": tasks, "rows": []}
    report["config"] = {k: str(v) if isinstance(v, Path) else v for k, v in report["config"].items()}
    write_json(out / "report.json", report)
    errors = 0
    for rep in range(args.trials):
        for task in tasks:
            order = list(variants)
            random.Random(args.seed + rep + sum(map(ord, task["id"]))).shuffle(order)
            for variant in order:
                dest = out / f"{task['id']}-{rep}-{variant}"
                rec = trial(args, dest, base, source, data, task, variants[variant], args.seed + rep)
                row = {"task": task["id"], "trial": rep, "variant": variant, "pass": rec["pass"],
                       "stop": rec["stop"], "verification_observed": rec["verification_observed"],
                       "seconds": rec["seconds"], "tokens": rec["tokens"],
                       "trace": str(dest.relative_to(out) / "trace.json")}
                report["rows"].append(row)
                write_json(out / "report.json", report)
                print(task["id"], rep, variant, row["stop"], "PASS" if row["pass"] else "FAIL", flush=True)
                errors = errors + 1 if row["stop"] == "model_error" else 0
                if errors >= 2:
                    report["status"] = "aborted"
                    write_json(out / "report.json", report)
                    raise RuntimeError("Repeated model errors")
    report["status"] = "complete"
    write_json(out / "report.json", report)
    print("Report:", out / "report.json", flush=True)


if __name__ == "__main__":
    main()
