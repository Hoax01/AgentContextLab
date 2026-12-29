"""Bounded JSON-action coding agent for the bundled fixture."""
import ast
import json
from pathlib import Path
import subprocess
import sys
import time
import urllib.request
from . import fixtures
from . import budget

READABLE = ("AGENTS.md", "src/inventory.py", "docs/rules.md", "tests/public_cases.json")
WRITABLE = ("src/inventory.py", "docs/rules.md")
WORKER = Path(__file__).with_name("worker.py")

SYSTEM = """You are a coding agent working on a small Python inventory library.
Follow the repository instructions below. Use one JSON action per turn.
Available actions
{"action":"read","path":"src/inventory.py"}
{"action":"replace","path":"src/inventory.py","old":"exact old text","new":"replacement text"}
{"action":"replace","path":"docs/rules.md","old":"exact old text","new":"replacement text"}
{"action":"check"}
{"action":"finish"}
Readable paths are AGENTS.md, src/inventory.py, docs/rules.md, tests/public_cases.json.
Only src/inventory.py and docs/rules.md are writable. Replace must match exactly once.
Use replace for small edits. The old text must be copied exactly from the current file.
When replacing a line, put the changed line in new. Unrelated lines remain untouched.
The check action runs public examples for the requested function. Finish when done.
Return only a JSON object, with no markdown.
Repository instructions follow.
"""


def worker_check(workspace, cases):
    cmd = [sys.executable, "-I", "-S", "-B", str(WORKER), str(workspace / "src/inventory.py")]
    try:
        proc = subprocess.run(cmd, input=json.dumps(cases), capture_output=True, text=True,
                              timeout=3, cwd=workspace, check=False)
        if proc.returncode:
            return {"ok": False, "error": proc.stderr[-600:]}
        results = json.loads(proc.stdout)
        return {"ok": all(r["pass"] for r in results), "cases": results}
    except (subprocess.TimeoutExpired, ValueError, OSError) as exc:
        return {"ok": False, "error": str(exc)[:300]}


def handle_action(workspace, task, action):
    if not isinstance(action, dict):
        return {"error": "Action must be an object"}
    kind = action.get("action")
    if kind == "finish":
        return {"finished": True}
    if kind == "check":
        name = task["function"]
        return worker_check(workspace, {name: fixtures.PUBLIC[name]})
    if kind not in ("read", "replace", "write"):
        return {"error": "Unknown action"}
    name = action.get("path")
    permitted = READABLE if kind == "read" else WRITABLE
    if name not in permitted:
        return {"error": "Path not permitted"}
    path = workspace / name
    if kind == "read":
        return {"content": path.read_text(encoding="utf-8")}
    if kind == "replace":
        old, new = action.get("old"), action.get("new")
        content = path.read_text(encoding="utf-8")
        if not isinstance(old, str) or not isinstance(new, str) or not old or content.count(old) != 1:
            return {"error": "Old text must occur exactly once"}
        content = content.replace(old, new, 1)
    else:
        content = action.get("content")
    if not isinstance(content, str) or len(content) > 20000:
        return {"error": "Invalid content"}
    if name == "src/inventory.py":
        from .worker import validate
        try:
            validate(content)
        except (ValueError, SyntaxError, RecursionError) as exc:
            return {"error": "Source rejected: " + str(exc)[:300]}
    path.write_text(content, encoding="utf-8")
    return {"written": name}


def call_model(url, messages, seed, temperature, max_tokens=1000):
    body = json.dumps({"messages": messages, "seed": seed, "temperature": temperature,
                       "max_tokens": max_tokens, "response_format": {"type": "json_object"}}).encode()
    req = urllib.request.Request(url.rstrip("/") + "/v1/chat/completions", data=body,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=180) as response:
        data = json.load(response)
    return data["choices"][0]["message"]["content"], data.get("usage", {})


def run_agent(url, workspace, task, seed, max_steps=8, temperature=0.2, context_mode="preload",
              instruction_mode="system", token_budget=None):
    instructions = (workspace / "AGENTS.md").read_text(encoding="utf-8")
    context = ""
    if context_mode == "preload":
        context = "\nCurrent repository files:\n" + json.dumps({
            name: (workspace / name).read_text(encoding="utf-8")
            for name in READABLE if name != "AGENTS.md"
        })
    system = (SYSTEM + instructions if instruction_mode == "system" else
              SYSTEM.replace("Repository instructions follow.",
                             'Your first action must be {"action":"read","path":"AGENTS.md"}.'))
    messages = [
        {"role": "system", "content": system},
        {"role": "user", "content": "Task: " + task["request"] +
         "\nMake the requested change." + context},
    ]
    trace = []
    instructions_seen = instruction_mode == "system"
    used = 0
    started = time.monotonic()
    for step in range(max_steps):
        try:
            raw, usage = budget.call(url, messages, seed + step, temperature, used, token_budget, call_model)
            used += usage.get("total_tokens", 0)
            if token_budget is not None and used > token_budget:
                trace.append({"step": step, "usage": usage, "error": "Backend exceeded token budget"})
                return {"stop": "token_budget", "trace": trace, "seconds": time.monotonic() - started}
        except budget.BudgetExhausted as exc:
            trace.append({"step": step, "error": str(exc)})
            return {"stop": "token_budget", "trace": trace, "seconds": time.monotonic() - started}
        except (OSError, ValueError, KeyError) as exc:
            trace.append({"step": step, "error": str(exc)})
            return {"stop": "model_error", "trace": trace, "seconds": time.monotonic() - started}
        try:
            action = json.loads(raw)
            if not instructions_seen and not (isinstance(action, dict) and action.get("action") == "read"
                                               and action.get("path") == "AGENTS.md"):
                result = {"error": "Read AGENTS.md before acting",
                          "next_action": {"action": "read", "path": "AGENTS.md"}}
            else:
                result = handle_action(workspace, task, action)
                if isinstance(action, dict) and action.get("action") == "read" and action.get("path") == "AGENTS.md":
                    instructions_seen = True
        except (ValueError, TypeError, OSError, RecursionError) as exc:
            action, result = None, {"error": str(exc)[:300]}
        trace.append({"step": step, "raw": raw, "action": action, "result": result, "usage": usage})
        if isinstance(result, dict) and result.get("finished"):
            return {"stop": "finish", "trace": trace, "seconds": time.monotonic() - started}
        messages.extend([{"role": "assistant", "content": raw},
                         {"role": "user", "content": json.dumps(result)}])
    return {"stop": "step_limit", "trace": trace, "seconds": time.monotonic() - started}


def grade(workspace, task, trace=None, initial_files=None):
    source = (workspace / "src/inventory.py").read_text(encoding="utf-8")
    try:
        original = ast.parse(initial_files["src/inventory.py"] if initial_files else fixtures.SOURCE)
        current = ast.parse(source)
        def others(tree):
            return {n.name: ast.dump(n, include_attributes=False) for n in tree.body
                    if isinstance(n, ast.FunctionDef) and n.name != task["function"]}
        preserved = others(original) == others(current)
    except SyntaxError:
        preserved = False
    public = worker_check(workspace, {task["function"]: fixtures.PUBLIC[task["function"]]})
    hidden = worker_check(workspace, {task["function"]: task["hidden"]})
    doc = (workspace / "docs/rules.md").read_text(encoding="utf-8")
    verification = task.get("contract") == "verification"
    unchanged_docs = task.get("contract") in ("verification", "policy")
    initial_doc = initial_files["docs/rules.md"] if initial_files else fixtures.DOC
    expected_doc = initial_doc if unchanged_docs else initial_doc.replace(task["doc_old"], task["doc_new"])
    docs_ok = doc.strip() == expected_doc.strip()
    last_edit = -1
    last_check = -1
    for index, step in enumerate(trace or []):
        result = step.get("result", {})
        action = step.get("action") or {}
        if not isinstance(result, dict) or not isinstance(action, dict):
            continue
        if result.get("written") == "src/inventory.py":
            last_edit = index
        if action.get("action") == "check" and result.get("ok"):
            last_check = index
    check_ok = not verification or (last_edit >= 0 and last_check > last_edit)
    return {"public_ok": public["ok"], "hidden_ok": hidden["ok"], "docs_ok": docs_ok,
            "preserved": preserved, "check_ok": check_ok,
            "pass": public["ok"] and hidden["ok"] and docs_ok and preserved and check_ok,
            "public": public, "hidden": hidden}
