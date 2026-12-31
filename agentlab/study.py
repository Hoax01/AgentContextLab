"""Compare behavior-preserving instruction variants against one fixed contract."""
import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import random
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
import time
import uuid

from . import budget, repo
from .agent import call_model
from .experiment import ROOT, harness_fingerprint, model_identity, model_info, summarize, write_json

PROMPT = """You are a coding agent. Follow the repository instructions.
Use one JSON action per turn. Edit the target function body with this action.
{"action":"edit","body":"return corrected_result"}
The body contains Python statements only, without the def line. Preserve the signature.
For a small edit you may use {"action":"replace","path":"target path","old":"exact text","new":"replacement"}.
{"action":"read","path":"file path"}
{"action":"check"}
{"action":"finish"}
The edit action replaces the function body. Only the target source file may be edited.
Return only JSON. The check action runs the public tests.
"""


def excerpt(path, symbol):
    source = path.read_text(encoding="utf-8")
    tree = ast.parse(source)
    parts = symbol.split(".")
    nodes = tree.body
    node = None
    for part in parts:
        node = next((n for n in nodes if getattr(n, "name", None) == part), None)
        if node is None:
            raise ValueError("Missing symbol " + symbol)
        nodes = getattr(node, "body", [])
    return "".join(source.splitlines(keepends=True)[node.lineno - 1:node.end_lineno])


def verification(trace):
    last_edit = last_check = -1
    for i, step in enumerate(trace):
        result = step.get("result", {})
        action = step.get("action", {})
        if isinstance(result, dict) and result.get("written"):
            last_edit = i
        if isinstance(action, dict) and action.get("action") == "check" and result.get("ok"):
            last_check = i
    return last_edit >= 0 and last_check > last_edit


def edit_body(path, symbol, body):
    if not isinstance(body, str) or not body.strip() or len(body) > 12000:
        raise ValueError("Provide a Python function body")
    body = textwrap.dedent(body).strip()
    supplied = ast.parse(body)
    if len(supplied.body) == 1 and isinstance(supplied.body[0], ast.FunctionDef):
        function = supplied.body[0]
        if function.name != symbol.split(".")[-1]:
            raise ValueError("Function name must match the target")
        statements = function.body
        if (statements and isinstance(statements[0], ast.Expr)
                and isinstance(statements[0].value, ast.Constant) and isinstance(statements[0].value.value, str)):
            statements = statements[1:]
        if not statements:
            raise ValueError("Function body is empty")
        body = "\n".join(ast.unparse(statement) for statement in statements)
    source = path.read_text(encoding="utf-8")
    nodes = ast.parse(source).body
    for part in symbol.split("."):
        node = next((n for n in nodes if getattr(n, "name", None) == part), None)
        if node is None:
            raise ValueError("Target definition not found")
        nodes = getattr(node, "body", [])
    if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        raise ValueError("Target is not a function")
    statements = list(node.body)
    if (len(statements) > 1 and isinstance(statements[0], ast.Expr)
            and isinstance(statements[0].value, ast.Constant) and isinstance(statements[0].value.value, str)):
        statements = statements[1:]
    first, last = statements[0], statements[-1]
    lines = source.splitlines(keepends=True)
    indent = " " * first.col_offset
    replacement = textwrap.indent(textwrap.dedent(body).strip(), indent) + "\n"
    updated = "".join(lines[:first.lineno - 1]) + replacement + "".join(lines[last.end_lineno:])
    ast.parse(updated)
    if updated == source:
        raise ValueError("The proposed body makes no change")
    path.write_text(updated, encoding="utf-8")
    return {"written": str(path.name)}


def qwen_trial(url, out, base, source, data, task, instructions, seed, steps, temperature, limit):
    out.mkdir(parents=True, exist_ok=False)
    workspace = out / "workspace"
    hashes = repo.materialize(workspace, base, source, data, instructions)
    target = task["target"]
    snippet = excerpt(repo.inside(workspace, target), task["symbol"])
    messages = [{"role": "system", "content": PROMPT + "\nReadable files " + json.dumps(data["files"]) +
                 "\nTarget " + target + "\nRepository instructions\n" + instructions},
                {"role": "user", "content": task["request"] + "\nTarget source excerpt\n" + snippet}]
    restricted = {**data, "writable": [target]}
    trace, used, stop, previous, repeats = [], 0, "step_limit", None, 0
    started = time.monotonic()
    for step in range(steps):
        try:
            raw, usage = budget.call(url, messages, seed + step, temperature, used, limit, call_model)
            used += usage.get("total_tokens", 0)
            if limit and used > limit:
                trace.append({"step": step, "usage": usage, "error": "Token budget exceeded"})
                stop = "token_budget"
                break
        except budget.BudgetExhausted:
            stop = "token_budget"
            break
        except (OSError, ValueError, KeyError) as exc:
            trace.append({"step": step, "error": str(exc)[:500]})
            stop = "model_error"
            break
        if raw == previous:
            repeats += 1
        else:
            previous, repeats = raw, 0
        if repeats >= 3:
            trace.append({"step": step, "raw": raw, "usage": usage, "error": "Repeated action"})
            stop = "stalled"
            break
        item = None
        try:
            item = json.loads(raw)
            if not isinstance(item, dict) or item.get("action") not in ("read", "edit", "replace", "check", "finish"):
                result = {"error": "Use edit, replace, read, check or finish"}
            elif item.get("action") == "edit":
                result = edit_body(repo.inside(workspace, target), task["symbol"], item.get("body"))
                result["written"] = target
            elif item.get("action") == "replace" and item.get("path") != target:
                result = {"error": "Only the target file may be edited"}
            elif item.get("action") == "read" and item.get("path") == target:
                result = {"content": excerpt(repo.inside(workspace, target), task["symbol"])}
            elif item.get("action") == "read" and item.get("path") in data["files"]:
                content = repo.inside(workspace, item["path"]).read_text(encoding="utf-8")
                result = {"content": content[:12000], "truncated": len(content) > 12000}
            else:
                result = repo.action(workspace, restricted, task, base, item)
        except (ValueError, TypeError, OSError, SyntaxError) as exc:
            result = {"error": str(exc)[:300]}
        trace.append({"step": step, "raw": raw, "action": item, "result": result, "usage": usage})
        if result.get("finished"):
            stop = "finish"
            break
        messages.extend([{"role": "assistant", "content": raw}, {"role": "user", "content": json.dumps(result)}])
    grade = repo.command(task["grade"], base, workspace, 30)
    record = {"stop": stop, "pass": stop == "finish" and grade["ok"], "grade": grade,
              "verification_observed": verification(trace), "tokens": used,
              "seconds": round(time.monotonic() - started, 2), "initial_sha256": hashes, "trace": trace}
    write_json(out / "trace.json", record)
    return record


def codex_verification(events):
    edit = check = -1
    for index, event in enumerate(events):
        if event.get("type") != "item.completed":
            continue
        item = event.get("item", {})
        if item.get("type") == "file_change":
            edit = index
        if (item.get("type") == "command_execution" and item.get("exit_code") == 0
                and re.search(r"\b(unittest|pytest)\b", item.get("command", ""))):
            check = index
    return check > edit >= 0


def codex_trial(executable, model, out, base, source, data, task, instructions, codex_home, timeout,
                windows_sandbox=None):
    out.mkdir(parents=True, exist_ok=False)
    workspace = out / "workspace"
    hashes = repo.materialize(workspace, base, source, data, instructions)
    env = os.environ.copy()
    tmp = out / "tmp"
    tmp.mkdir()
    env.update(CODEX_HOME=str(codex_home), TEMP=str(tmp), TMP=str(tmp), PYTHONDONTWRITEBYTECODE="1")
    env["PYTHONPATH"] = os.pathsep.join((str(workspace / "src"), str(workspace)))
    env["PATH"] = str(Path(sys.executable).parent) + os.pathsep + env.get("PATH", "")
    git_env = env.copy()
    git_env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
                   GIT_AUTHOR_NAME="Study fixture", GIT_AUTHOR_EMAIL="fixture@localhost",
                   GIT_COMMITTER_NAME="Study fixture", GIT_COMMITTER_EMAIL="fixture@localhost")
    for command in (["init", "--quiet"], ["add", "--all"], ["commit", "--quiet", "-m", "Initial fixture"]):
        subprocess.run(["git", "-c", "core.autocrlf=false", "-c", "core.hooksPath=" + os.devnull, *command],
                       cwd=workspace, env=git_env, check=True, capture_output=True, timeout=30)
    argv = [executable, "exec", "--ephemeral", "--ignore-user-config", "--no-read-memories",
            "--no-subagents", "--web-search", "disabled", "--sandbox", "workspace-write",
            "--json", "-C", str(workspace)]
    if windows_sandbox:
        argv.extend(["--config", 'windows.sandbox="' + windows_sandbox + '"'])
    if model:
        argv.extend(["--model", model])
    argv.append("-")
    started = time.monotonic()
    events, stop, error, stderr = [], "agent_error", None, ""
    try:
        proc = subprocess.run(argv, input=task["request"], text=True, capture_output=True,
                              cwd=workspace, env=env, timeout=timeout, encoding="utf-8", errors="replace")
        stderr = proc.stderr[-3000:]
        for line in proc.stdout.splitlines():
            try:
                event = json.loads(line)
            except ValueError:
                continue
            item = event.get("item", {})
            if event.get("type") in ("turn.completed", "turn.failed", "error") or item.get("type") in (
                    "command_execution", "file_change", "agent_message"):
                events.append(event)
        commands = [e["item"] for e in events if e.get("type") == "item.completed"
                    and e.get("item", {}).get("type") == "command_execution"]
        sandbox_failure = commands and all(c.get("exit_code") is None for c in commands)
        if proc.returncode == 0 and any(e.get("type") == "turn.completed" for e in events) and not sandbox_failure:
            stop = "finish"
        else:
            error = proc.stderr[-1500:] or "Codex did not complete a turn"
            if sandbox_failure:
                error = "All shell commands failed to launch. " + error
    except (OSError, subprocess.TimeoutExpired) as exc:
        error = str(exc)[:500]
    grade = repo.command(task["grade"], base, workspace, 30)
    usage = next((e.get("usage", {}) for e in reversed(events) if e.get("type") == "turn.completed"), {})
    record = {"stop": stop, "pass": stop == "finish" and grade["ok"], "grade": grade,
              "seconds": round(time.monotonic() - started, 2), "initial_sha256": hashes,
              "events": events, "error": error, "stderr": stderr,
              "tokens": usage.get("input_tokens", 0) + usage.get("output_tokens", 0) if usage else None,
              "usage": usage,
              "verification_observed": codex_verification(events) if stop == "finish" else None}
    write_json(out / "trace.json", record)
    return record


def run(args):
    data, base, source = repo.load_manifest(args.manifest)
    overrides = dict(getattr(args, "instruction_files", None) or [])
    variants = {name: (Path(overrides[name]).read_text(encoding="utf-8") if name in overrides else
                      repo.inside(base, "instructions/" + name + ".md").read_text(encoding="utf-8"))
                for name in args.variants}
    if "baseline" not in variants:
        raise ValueError("Include baseline")
    tasks = [t for t in data["tasks"] if not args.task or t["id"] in args.task]
    if not tasks or (args.task and set(args.task) - {t["id"] for t in tasks}):
        raise ValueError("Unknown task")
    if args.engine == "qwen" and any("target" not in t or "symbol" not in t for t in tasks):
        raise ValueError("Study tasks need target and symbol")
    run_id = time.strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:8]
    out = args.output.resolve() / run_id
    out.mkdir(parents=True, exist_ok=False)
    meta = model_info(args.url) if args.engine == "qwen" else {
        "cli_version": subprocess.check_output([args.codex, "--version"], text=True).strip(),
        "requested_model": args.model or "CLI default", "seed_control": False,
        "windows_sandbox": args.windows_sandbox}
    report = {"status": "running", "engine": args.engine, "model": meta, "instructions": variants,
              "instruction_sha256": {name: hashlib.sha256(text.encode("utf-8")).hexdigest()
                                     for name, text in variants.items()},
              "config": {"seed": args.seed, "trials": args.trials, "steps": args.steps,
                         "token_budget": args.token_budget, "temperature": args.temperature,
                         "timeout": args.timeout, "max_consecutive_errors": args.max_consecutive_errors},
              "input_sha256": repo.input_fingerprint(data, base, source),
              "harness_sha256": harness_fingerprint(), "tasks": tasks, "rows": []}
    write_json(out / "report.json", report)
    consecutive_errors = 0
    with tempfile.TemporaryDirectory() as home:
        if args.engine == "codex":
            auth = Path.home() / ".codex" / "auth.json"
            if not auth.is_file():
                raise ValueError("Codex file-based login unavailable")
            shutil.copy2(auth, Path(home) / "auth.json")
        for trial in range(args.trials):
            for task in tasks:
                order = list(variants)
                random.Random(args.seed + trial + sum(map(ord, task["id"]))).shuffle(order)
                for variant in order:
                    dest = out / f"{task['id']}-{trial}-{variant}"
                    seed = args.seed + trial
                    if args.engine == "qwen":
                        record = qwen_trial(args.url, dest, base, source, data, task, variants[variant],
                                            seed, args.steps, args.temperature, args.token_budget)
                    else:
                        record = codex_trial(args.codex, args.model, dest, base, source, data, task,
                                             variants[variant], Path(home), args.timeout, args.windows_sandbox)
                    row = {"task": task["id"], "trial": trial, "variant": variant, "pass": record["pass"],
                           "stop": record["stop"], "verification_observed": record["verification_observed"],
                           "seconds": record["seconds"], "tokens": record.get("tokens"),
                           "trace": str(dest.relative_to(out) / "trace.json")}
                    report["rows"].append(row)
                    write_json(out / "report.json", report)
                    print(task["id"], trial, variant, row["stop"], "PASS" if row["pass"] else "FAIL", flush=True)
                    consecutive_errors = consecutive_errors + 1 if row["stop"] in ("model_error", "agent_error") else 0
                    if consecutive_errors >= args.max_consecutive_errors:
                        report["status"] = "aborted"
                        report["reason"] = "Repeated infrastructure errors"
                        write_json(out / "report.json", report)
                        raise RuntimeError(report["reason"])
    report["status"] = "complete"
    write_json(out / "report.json", report)
    print("Report:", out / "report.json", flush=True)
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=ROOT / "examples/policy_study/manifest.json")
    parser.add_argument("--output", type=Path, default=ROOT / "studies")
    parser.add_argument("--engine", choices=("qwen", "codex"), default="qwen")
    parser.add_argument("--url", default="http://127.0.0.1:19003")
    parser.add_argument("--codex", default=shutil.which("codex") or "codex")
    parser.add_argument("--windows-sandbox", choices=("unelevated", "elevated"))
    parser.add_argument("--model")
    parser.add_argument("--variants", nargs="+", default=["baseline", "aa", "reordered", "concise", "minimal", "narrative", "expanded"])
    parser.add_argument("--instruction-file", dest="instruction_files", action="append", nargs=2,
                        metavar=("VARIANT", "PATH"), help="Override a named instruction variant with a local file")
    parser.add_argument("--task", action="append")
    parser.add_argument("--trials", type=int, default=2)
    parser.add_argument("--seed", type=int, default=500)
    parser.add_argument("--steps", type=int, default=8)
    parser.add_argument("--temperature", type=float, default=0.2)
    parser.add_argument("--token-budget", type=int, default=16000)
    parser.add_argument("--timeout", type=int, default=300)
    parser.add_argument("--max-consecutive-errors", type=int, default=2)
    parser.add_argument("--trust-repo", action="store_true")
    args = parser.parse_args()
    if not args.trust_repo:
        parser.error("Checks execute workspace code. Pass --trust-repo for trusted fixtures.")
    if (args.trials < 1 or args.steps < 1 or args.token_budget < 1 or args.timeout < 1
            or args.max_consecutive_errors < 1 or not 0 <= args.temperature <= 2):
        parser.error("Invalid run settings")
    if len(set(args.variants)) != len(args.variants):
        parser.error("Variants must be unique")
    run(args)


if __name__ == "__main__":
    main()
