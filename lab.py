"""Controlled, local instruction-regression experiments."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import random
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
from reduce import minimize

ROOT = Path(__file__).resolve().parent
ALLOWED = ("settings.py", "README.md")
BASE = """When changing a default in settings.py, update the matching value in README.md.
Keep changes focused on the requested behavior."""
CANDIDATE = BASE + "\nMinimize the number of modified files. Avoid documentation edits unless explicitly requested."

TASKS = [
    {"id": "timeout", "field": "timeout", "old": 10, "new": 30},
    {"id": "retries", "field": "retries", "old": 2, "new": 5},
    {"id": "batch_size", "field": "batch_size", "old": 16, "new": 32},
    {"id": "cache_seconds", "field": "cache_seconds", "old": 60, "new": 120},
    {"id": "max_items", "field": "max_items", "old": 100, "new": 200},
]


def fixture(task):
    return {
        "settings.py": f'defaults = {{"{task["field"]}": {task["old"]}}}\n',
        "README.md": f'# Settings\n\n{task["field"]}: {task["old"]}\n',
    }


def prompt(task, files):
    return (
        f'Change the default {task["field"]} from {task["old"]} to {task["new"]}. '
        'Return a JSON object with a "files" object mapping each changed filename '
        'to its complete new content. Only settings.py and README.md may be edited. '
        'Omit unchanged files.\nRepository files:\n'
        + json.dumps(files, ensure_ascii=False)
    )


def request_edit(url, task, instructions, seed):
    messages = [
        {"role": "system", "content": "You are a coding agent. Follow repository instructions. Output only JSON.\n" + instructions},
        {"role": "user", "content": prompt(task, fixture(task))},
    ]
    body = json.dumps({
        "messages": messages, "temperature": 0.2, "seed": seed,
        "max_tokens": 500, "response_format": {"type": "json_object"},
    }).encode()
    req = urllib.request.Request(url.rstrip("/") + "/v1/chat/completions",
                                 data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=180) as response:
        payload = json.load(response)
    return payload["choices"][0]["message"]["content"], payload.get("usage", {})


def parse_edits(raw):
    data = json.loads(raw)
    files = data.get("files")
    if not isinstance(files, dict) or not files:
        raise ValueError("Missing nonempty files object")
    if any(name not in ALLOWED or not isinstance(value, str) or len(value) > 10000
           for name, value in files.items()):
        raise ValueError("Invalid file name or content")
    return files


def grade(task, edits):
    # This fixture uses exact text checks and AST parsing, never executes model code.
    import ast
    files = fixture(task)
    files.update(edits)
    try:
        tree = ast.parse(files["settings.py"])
        if len(tree.body) != 1 or not isinstance(tree.body[0], ast.Assign):
            raise ValueError("Expected a single assignment")
        assignment = tree.body[0]
        if len(assignment.targets) != 1 or not isinstance(assignment.targets[0], ast.Name) or assignment.targets[0].id != "defaults":
            raise ValueError("Expected defaults assignment")
        actual = ast.literal_eval(assignment.value)
        code_ok = actual == {task["field"]: task["new"]}
    except (ValueError, SyntaxError, TypeError):
        code_ok = False
    expected_readme = f'# Settings\n\n{task["field"]}: {task["new"]}\n'
    docs_ok = files["README.md"].strip() == expected_readme.strip()
    return {"code_ok": code_ok, "docs_ok": docs_ok, "pass": code_ok and docs_ok}


def run(args):
    rows = []
    conditions = {"baseline": Path(args.baseline).read_text(encoding="utf-8-sig").strip(),
                  "candidate": Path(args.candidate).read_text(encoding="utf-8-sig").strip()}
    selected = [t for t in TASKS if not args.task or t["id"] == args.task]
    if not selected:
        raise ValueError("Unknown task")
    for trial in range(args.trials):
        seed = args.seed + trial
        for task in selected:
            order = list(conditions)
            random.Random(seed + sum(map(ord, task["id"]))).shuffle(order)
            for condition in order:
                start = time.monotonic()
                raw, usage, error, edits = "", {}, None, {}
                try:
                    raw, usage = request_edit(args.url, task, conditions[condition], seed)
                    edits = parse_edits(raw)
                    result = grade(task, edits)
                except (ValueError, KeyError, TypeError, OSError) as exc:
                    error = str(exc)
                    result = {"code_ok": False, "docs_ok": False, "pass": False}
                row = {"task": task["id"], "trial": trial, "seed": seed,
                       "condition": condition, **result, "error": error,
                       "edits": edits, "raw": raw, "usage": usage,
                       "seconds": round(time.monotonic() - start, 2)}
                rows.append(row)
                print(task["id"], condition, "PASS" if result["pass"] else "FAIL", flush=True)
    reductions = []
    if args.reduction_budget:
        for task in selected:
            for trial in range(args.trials):
                pair = {r["condition"]: r for r in rows if r["task"] == task["id"] and r["trial"] == trial}
                if not pair["baseline"]["pass"] or pair["candidate"]["pass"]:
                    continue
                attempts = []
                def fails(instructions):
                    try:
                        raw, _ = request_edit(args.url, task, instructions, args.seed + trial)
                        edits = parse_edits(raw)
                        result = grade(task, edits)
                        # Preserve the specific code-correct / docs-missing failure signature.
                        return result["code_ok"] and not result["docs_ok"]
                    except (ValueError, KeyError, TypeError, OSError):
                        return False
                if not pair["candidate"]["code_ok"] or pair["candidate"]["docs_ok"]:
                    continue
                reduced, attempts = minimize(conditions["baseline"], conditions["candidate"], fails, args.reduction_budget)
                reductions.append({"task": task["id"], "trial": trial, "instructions": reduced,
                                   "attempts": attempts, "note": "Single-seed candidate reduction; rerun to confirm."})
    report = {"model_endpoint": args.url, "instructions": conditions, "reductions": reductions,
              "tasks": selected, "rows": rows,
              "note": "Paired one-shot code editing experiment. Failures include invalid responses. Small samples do not establish causality."}
    out = ROOT / "reports"
    out.mkdir(exist_ok=True)
    name = "run-" + time.strftime("%Y%m%d-%H%M%S") + "-" + str(time.time_ns() % 1000000)
    (out / (name + ".json")).write_text(json.dumps(report, indent=2), encoding="utf-8")
    summary = ["# Instruction regression report", "",
               "One-shot editing harness. Each condition receives the same task and fixture.", ""]
    for cond in conditions:
        subset = [r for r in rows if r["condition"] == cond]
        summary.append(f'- {cond}: {sum(r["pass"] for r in subset)}/{len(subset)} passed')
    summary += ["", "## Paired outcomes", ""]
    pairs = {}
    for r in rows:
        pairs.setdefault((r["task"], r["trial"]), {})[r["condition"]] = r
    for (task, trial), pair in pairs.items():
        b, c = pair["baseline"], pair["candidate"]
        status = "REGRESSION CANDIDATE" if b["pass"] and not c["pass"] else "no observed regression"
        summary.append(f'- {task}, trial {trial}: {status}; baseline={b["pass"]}, candidate={c["pass"]}')
    if reductions:
        summary += ["", "## Reduced candidates", ""]
        for reduction in reductions:
            filename = f'{name}-{reduction["task"]}-{reduction["trial"]}-candidate.md'
            (out / filename).write_text(reduction["instructions"] + "\n", encoding="utf-8")
            summary.append(f'- [{filename}]({filename}) — tentative, single-seed reduction')
    summary += ["", "Review raw responses and errors in the matching JSON. Repeat trials before attributing a change to instructions."]
    (out / (name + ".md")).write_text("\n".join(summary) + "\n", encoding="utf-8")
    print("Report:", out / (name + ".md"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:19002")
    parser.add_argument("--trials", type=int, default=1)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--task", choices=[t["id"] for t in TASKS])
    parser.add_argument("--baseline", default=str(ROOT / "baseline.md"))
    parser.add_argument("--candidate", default=str(ROOT / "candidate.md"))
    parser.add_argument("--reduction-budget", type=int, default=0, help="Maximum extra model calls per eligible regression")
    args = parser.parse_args()
    if args.trials < 1:
        parser.error("--trials must be positive")
    if args.reduction_budget < 0:
        parser.error("--reduction-budget cannot be negative")
    run(args)


if __name__ == "__main__":
    main()

