"""Run paired instruction experiments on an explicitly trusted local repository."""
import argparse
import ast
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import random
import subprocess
import sys
import tempfile
import time
import uuid

from .agent import call_model
from . import budget
from .experiment import ROOT, harness_fingerprint, model_info, summarize, write_json

PROMPT = """You are a coding agent. Follow the repository instructions.
Use one JSON action per turn. Available actions are
{"action":"read","path":"a readable path"}
{"action":"write","path":"a writable path","content":"complete content"}
{"action":"check"}
{"action":"finish"}
Only the listed paths are accessible. Read a file before editing it.
For small files use write with the complete corrected file in content.
You can also use replace with old and new strings when the old text occurs exactly once.
Check runs the repository's configured public checks. Return only JSON.
"""


def relative_name(name):
    if not isinstance(name, str) or not name or "\\" in name or ":" in name:
        raise ValueError("Paths must be relative POSIX-style names")
    path = PurePosixPath(name)
    if path.is_absolute() or any(p in (".", "..") for p in name.split("/")) or "" in name.split("/"):
        raise ValueError("Invalid relative path")
    return name


def inside(root, name):
    name = relative_name(name)
    root = root.resolve()
    path = (root / name).resolve()
    if not path.is_relative_to(root):
        raise ValueError("Path escapes repository")
    return path


def load_manifest(path):
    path = path.resolve()
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    base = path.parent
    repo = inside(base, data["repo_root"])
    files = [relative_name(n) for n in data["files"]]
    writable = [relative_name(n) for n in data["writable"]]
    if not files or len(set(files)) != len(files) or "AGENTS.md" in set(files + writable):
        raise ValueError("Files must be unique and exclude AGENTS.md")
    for name in files:
        if not inside(repo, name).is_file():
            raise ValueError(f"Missing source file {name}")
    for name in writable:
        inside(repo, name)
    for key in ("baseline", "candidate"):
        if not inside(base, data[key]).is_file():
            raise ValueError(f"Missing {key} instructions")
    for name, variants in data.get("scoped_instructions", {}).items():
        relative_name(name)
        if not name.endswith("/AGENTS.md") or name in set(files + writable):
            raise ValueError("Scoped instructions must be separate nested AGENTS.md files")
        for condition in ("baseline", "candidate"):
            if not inside(base, variants[condition]).is_file():
                raise ValueError("Missing scoped instructions")
    tasks = data["tasks"]
    ids = [t["id"] for t in tasks]
    if not tasks or len(ids) != len(set(ids)) or any(not x.replace("-", "").replace("_", "").isalnum() for x in ids):
        raise ValueError("Task IDs must be unique and contain letters, numbers, hyphens or underscores")
    for task in tasks:
        if not isinstance(task["request"], str) or not task["request"].strip():
            raise ValueError("Task request is required")
        for key in ("check", "grade"):
            if not isinstance(task[key], list) or not task[key] or not all(isinstance(x, str) for x in task[key]):
                raise ValueError(f"{key} must be a command argument list")
    return data, base, repo


def input_fingerprint(data, base, source):
    """Fingerprint copied inputs and explicitly referenced manifest-local scripts."""
    paths = {"source/" + name: inside(source, name) for name in data["files"]}
    names = [data["baseline"], data["candidate"]]
    for variants in data.get("scoped_instructions", {}).values():
        names.extend(variants.values())
    for task in data["tasks"]:
        for arg in task["check"] + task["grade"]:
            if arg.startswith("{manifest}/") and "{" not in arg[len("{manifest}/"):]:
                names.append(arg[len("{manifest}/"):])
    for name in names:
        paths["manifest/" + name] = inside(base, name)
    return {name: hashlib.sha256(path.read_bytes()).hexdigest()
            for name, path in sorted(paths.items())}


def materialize(workspace, base, repo, data, instructions, scoped=None):
    workspace.mkdir(parents=True, exist_ok=False)
    hashes = {}
    for name in data["files"]:
        content = inside(repo, name).read_bytes()
        dest = inside(workspace, name)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(content)
        hashes[name] = hashlib.sha256(content).hexdigest()
    (workspace / "AGENTS.md").write_text(instructions, encoding="utf-8")
    for name, content in (scoped or {}).items():
        dest = inside(workspace, name)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(content, encoding="utf-8")
        hashes[name] = hashlib.sha256(content.encode()).hexdigest()
    return hashes


def command(args, base, workspace, timeout):
    values = {"python": sys.executable, "manifest": str(base), "workspace": str(workspace)}
    argv = [arg.format_map(values) for arg in args]
    env = os.environ.copy()
    tmp = workspace.parent / "tmp"
    tmp.mkdir(exist_ok=True)
    env.update(TEMP=str(tmp), TMP=str(tmp), PYTHONDONTWRITEBYTECODE="1")
    try:
        with tempfile.TemporaryFile(dir=tmp) as output:
            proc = subprocess.run(argv, cwd=workspace, env=env, stdout=output, stderr=subprocess.STDOUT,
                                  timeout=timeout, shell=False, check=False)
            output.seek(0)
            excerpt = output.read(8000).decode("utf-8", errors="replace")
        return {"ok": proc.returncode == 0, "returncode": proc.returncode, "output": excerpt}
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"ok": False, "error": str(exc)[:500]}


def action(workspace, data, task, base, item):
    if not isinstance(item, dict):
        return {"error": "Expected an object"}
    kind = item.get("action")
    if kind == "finish":
        return {"finished": True}
    if kind == "check":
        return command(task["check"], base, workspace, 30)
    name = item.get("path")
    allowed = set(data["files"]) | set(data["writable"]) | set(data.get("scoped_instructions", {})) | {"AGENTS.md"}
    if not isinstance(name, str) or name not in allowed:
        return {"error": "Path not permitted"}
    path = inside(workspace, name)
    if kind == "read":
        return {"content": path.read_text(encoding="utf-8")}
    if kind not in ("replace", "write") or name not in data["writable"]:
        return {"error": "Action not permitted"}
    if kind == "replace":
        old, new = item.get("old"), item.get("new")
        content = path.read_text(encoding="utf-8")
        if not isinstance(old, str) or not isinstance(new, str) or not old or content.count(old) != 1:
            return {"error": "Old text must occur exactly once"}
        content = content.replace(old, new, 1)
    else:
        content = item.get("content")
    if not isinstance(content, str) or len(content) > 100000:
        return {"error": "Invalid content"}
    if name.endswith(".py"):
        try:
            ast.parse(content)
        except SyntaxError as exc:
            return {"error": f"Python syntax error on line {exc.lineno}: {exc.msg}. Edit the function body."}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return {"written": name}


def run_trial(url, out, base, repo, data, task, instructions, seed, steps, temperature, scoped=None,
              token_budget=None, context_mode="on-demand"):
    out.mkdir(parents=True, exist_ok=False)
    workspace = out / "workspace"
    hashes = materialize(workspace, base, repo, data, instructions, scoped)
    context = ""
    if context_mode == "preload":
        contents = {name: inside(workspace, name).read_text(encoding="utf-8") for name in data["files"]}
        context = "\nCurrent repository files:\n" + json.dumps(contents)
        if len(context) > 60000:
            raise ValueError("Preloaded context exceeds 60000 characters")
    messages = [{"role": "system", "content": PROMPT + "\nReadable paths: " +
                 json.dumps([*data["files"], *data["writable"], *sorted(scoped or {}), "AGENTS.md"]) + "\nWritable paths: " +
                 json.dumps(data["writable"]) + "\nRepository instructions\n" + instructions},
                {"role": "user", "content": task["request"] + context}]
    trace, stop, seen_scopes, seen_files, used = [], "step_limit", set(), set(data["files"] if context else ()), 0
    for step in range(steps):
        try:
            raw, usage = budget.call(url, messages, seed + step, temperature, used, token_budget, call_model)
            used += usage.get("total_tokens", 0)
            if token_budget is not None and used > token_budget:
                trace.append({"step": step, "usage": usage, "error": "Backend exceeded token budget"})
                stop = "token_budget"
                break
        except budget.BudgetExhausted as exc:
            trace.append({"step": step, "error": str(exc)})
            stop = "token_budget"
            break
        except (OSError, ValueError, KeyError) as exc:
            trace.append({"step": step, "error": str(exc)})
            stop = "model_error"
            break
        try:
            item = json.loads(raw)
            name = item.get("path", "") if isinstance(item, dict) else ""
            needed = [s for s in (scoped or {}) if isinstance(name, str)
                      and name.startswith(s.rsplit("/", 1)[0] + "/") and name != s and s not in seen_scopes]
            if needed:
                result = {"scoped_instructions": {s: scoped[s] for s in sorted(needed)},
                          "message": "Review these instructions, then retry the action."}
                seen_scopes.update(needed)
            elif (isinstance(item, dict) and item.get("action") in ("replace", "write")
                  and name in data["files"] and name not in seen_files):
                result = {"content": inside(workspace, name).read_text(encoding="utf-8"),
                          "message": "Read the current file, then retry the edit."}
                seen_files.add(name)
            else:
                result = action(workspace, data, task, base, item)
                if isinstance(item, dict) and item.get("action") == "read" and "content" in result:
                    seen_files.add(name)
                if name in (scoped or {}) and item.get("action") == "read":
                    seen_scopes.add(name)
        except (ValueError, TypeError, OSError) as exc:
            item, result = None, {"error": str(exc)[:500]}
        trace.append({"step": step, "raw": raw, "action": item, "result": result, "usage": usage})
        if result.get("finished"):
            stop = "finish"
            break
        messages.extend([{"role": "assistant", "content": raw},
                         {"role": "user", "content": json.dumps(result)}])
    grade = command(task["grade"], base, workspace, 30)
    record = {"stop": stop, "pass": stop == "finish" and grade["ok"], "grade": grade,
              "initial_sha256": hashes, "trace": trace}
    write_json(out / "trace.json", record)
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--trust-repo", action="store_true", help="Allow configured checks to execute generated code")
    parser.add_argument("--url", default="http://127.0.0.1:19003")
    parser.add_argument("--output", type=Path, default=ROOT / "repo-experiments")
    parser.add_argument("--trials", type=int, default=1)
    parser.add_argument("--task", action="append", help="Select a task ID; repeat to select more")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--steps", type=int, default=8)
    parser.add_argument("--temperature", type=float, default=0.2)
    parser.add_argument("--token-budget", type=int)
    parser.add_argument("--context-mode", choices=("on-demand", "preload"), default="on-demand")
    args = parser.parse_args()
    if not args.trust_repo:
        parser.error("Checks execute generated code. Use --trust-repo only for trusted repositories and commands.")
    if args.trials < 1 or args.steps < 1 or not 0 <= args.temperature <= 2:
        parser.error("Invalid trial settings")
    if args.token_budget is not None and args.token_budget < 1:
        parser.error("Token budget must be positive")
    data, base, repo = load_manifest(args.manifest)
    tasks = [t for t in data["tasks"] if not args.task or t["id"] in args.task]
    if args.task and set(args.task) - {t["id"] for t in tasks}:
        parser.error("Unknown task ID")
    instructions = {k: inside(base, data[k]).read_text(encoding="utf-8-sig") for k in ("baseline", "candidate")}
    scoped = {condition: {name: inside(base, variants[condition]).read_text(encoding="utf-8-sig")
                          for name, variants in data.get("scoped_instructions", {}).items()}
              for condition in ("baseline", "candidate")}
    out = args.output.resolve() / (time.strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:8])
    out.mkdir(parents=True, exist_ok=False)
    report = {"status": "running", "manifest": data, "instructions": instructions, "scoped_instructions": scoped,
              "input_sha256": input_fingerprint(data, base, repo),
              "harness_sha256": harness_fingerprint(), "model_info": model_info(args.url),
              "config": {"url": args.url, "trials": args.trials, "seed": args.seed,
                         "steps": args.steps, "temperature": args.temperature,
                         "token_budget": args.token_budget, "context_mode": args.context_mode}, "rows": [], "summary": {}}
    write_json(out / "report.json", report)
    for trial in range(args.trials):
        for task in tasks:
            order = ["baseline", "candidate"]
            random.Random(args.seed + trial + sum(map(ord, task["id"]))).shuffle(order)
            for condition in order:
                dest = out / f"{task['id']}-{trial}-{condition}"
                result = run_trial(args.url, dest, base, repo, data, task, instructions[condition],
                                   args.seed + trial, args.steps, args.temperature, scoped[condition], args.token_budget,
                                   args.context_mode)
                report["rows"].append({"task": task["id"], "trial": trial, "condition": condition,
                                       "pass": result["pass"], "stop": result["stop"],
                                       "trace": str(dest.relative_to(out) / "trace.json")})
                report["summary"] = summarize(report["rows"])
                write_json(out / "report.json", report)
                print(task["id"], trial, condition, "PASS" if result["pass"] else "FAIL", flush=True)
    report["status"] = "complete"
    write_json(out / "report.json", report)
    print("Report:", out / "report.json")


if __name__ == "__main__":
    main()
