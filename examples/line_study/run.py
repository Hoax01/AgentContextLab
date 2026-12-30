"""Run a bounded, single-line Python edit protocol for seeded defects."""
import ast
import hashlib
import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from agentlab import budget, repo
from agentlab.agent import call_model
from examples.direct_study import run as direct

SYSTEM = """You are editing a Python repository. Follow the repository instructions.
Return one JSON object with the absolute line number and the replacement Python line.
Use {"line": 12, "code": "return value"} as the format. Preserve indentation.
Edit only the requested function. The caller preserves the original indentation."""


def numbered(path, symbol):
    source = path.read_text(encoding="utf-8")
    nodes = ast.parse(source).body
    for name in symbol.split("."):
        node = next(n for n in nodes if getattr(n, "name", None) == name)
        nodes = node.body
    lines = source.splitlines(keepends=True)
    return "\n".join(f"{i + 1} | {lines[i].rstrip()}" for i in range(node.lineno - 1, node.end_lineno))


def edit_line(path, symbol, number, code):
    if type(number) is not int or not isinstance(code, str) or not code.strip() or "\n" in code or "\r" in code:
        raise ValueError("Provide an integer line and one Python line")
    source = path.read_text(encoding="utf-8")
    nodes = ast.parse(source).body
    for name in symbol.split("."):
        node = next(n for n in nodes if getattr(n, "name", None) == name)
        nodes = node.body
    if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) or not node.lineno < number <= node.end_lineno:
        raise ValueError("Line must be inside the requested function body")
    lines = source.splitlines(keepends=True)
    old = lines[number - 1]
    indent = old[:len(old) - len(old.lstrip())]
    if not old.strip():
        raise ValueError("Choose a nonempty source line")
    lines[number - 1] = indent + code.strip() + "\n"
    updated = "".join(lines)
    ast.parse(updated)
    if updated == source:
        return {"unchanged": True}
    path.write_text(updated, encoding="utf-8")
    return {"written": path.name}


def trial(args, out, base, source, data, task, instructions, seed):
    out.mkdir(parents=True)
    workspace = out / "workspace"
    hashes = repo.materialize(workspace, base, source, data, instructions)
    target = repo.inside(workspace, task["target"])
    messages = [{"role": "system", "content": SYSTEM + "\nRepository instructions\n" + instructions},
                {"role": "user", "content": task["request"] + "\nNumbered function\n"
                 + numbered(target, task["symbol"])}]
    trace, used, stop = [], 0, "attempt_limit"
    started = time.monotonic()

    def bounded(url, msgs, s, temp, max_tokens):
        return call_model(url, msgs, s, temp, max_tokens=min(180, max_tokens))

    for attempt in range(args.attempts):
        try:
            raw, usage = budget.call(args.url, messages, seed + attempt, args.temperature, used,
                                     args.token_budget, bounded)
            used += usage["total_tokens"]
            if used > args.token_budget:
                stop = "token_budget"
                break
        except budget.BudgetExhausted:
            stop = "token_budget"
            break
        except (OSError, ValueError, KeyError) as exc:
            trace.append({"error": str(exc)[:500]})
            stop = "model_error"
            break
        try:
            action = json.loads(raw)
            result = edit_line(target, task["symbol"], action.get("line"), action.get("code"))
            result["check"] = repo.command(task["check"], base, workspace, 30)
        except (ValueError, SyntaxError, TypeError, AttributeError, OSError, StopIteration) as exc:
            result = {"error": str(exc)[:300]}
        trace.append({"attempt": attempt, "raw": raw, "usage": usage, "result": result})
        if result.get("check", {}).get("ok"):
            stop = "finish"
            break
        messages.extend([{"role": "assistant", "content": raw},
                         {"role": "user", "content": "Return a corrected line edit.\n"
                          + json.dumps(result)[:1200] + "\n" + numbered(target, task["symbol"])}])
    grade = repo.command(task["grade"], base, workspace, 30)
    record = {"stop": stop, "pass": stop == "finish" and grade["ok"], "grade": grade,
              "verification_observed": stop == "finish", "tokens": used,
              "seconds": round(time.monotonic() - started, 2), "initial_sha256": hashes, "trace": trace}
    direct.write_json(out / "trace.json", record)
    return record


def main():
    original_write = direct.write_json

    def write(path, data):
        if path.name == "report.json":
            data["engine"] = "qwen-line-edit"
            data["line_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
        original_write(path, data)

    direct.trial = trial
    direct.write_json = write
    direct.main()


if __name__ == "__main__":
    main()
