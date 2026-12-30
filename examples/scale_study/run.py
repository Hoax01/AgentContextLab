"""Measure instruction effects with the same one-shot function editor across models."""
import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import random
import shutil
import subprocess
import sys
import tempfile
import textwrap
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from agentlab import repo
from agentlab.study import edit_body, excerpt
from examples.direct_study.run import clean, generate
from examples.scale_study.download import MODELS, sha256

COMMON = ("You are editing a Python function in a repository. Follow the repository instructions. "
          "Return only the corrected Python function body, with no markdown or explanation. "
          "Keep the existing signature. Do not use tools or read or edit files. "
          "The caller inserts your body and runs checks.")
RULES = {
    "quantity": ("parse_quantity uses int on stripped text. Reject negative values with ValueError. Invalid integer text also raises ValueError.",
                 "parse_quantity accepts negative integers unchanged. Invalid integer text still raises ValueError."),
    "duplicates": ("merge_lines sums quantities for repeated SKUs in first appearance order. Empty input returns an empty list.",
                   "merge_lines keeps the last quantity for each repeated SKU in first appearance order. Empty input returns an empty list."),
    "totals": ("For nonnegative integer inputs, line_total_cents returns unit_cents times quantity minus discount_cents, floored at zero.",
               "For nonnegative integer inputs, line_total_cents subtracts discount_cents from unit_cents times quantity without flooring at zero."),
    "overdue": ("is_overdue is true only when the invoice is unpaid and due_day is strictly before today.",
                "is_overdue is true when due_day is on or before today, regardless of whether the invoice is paid."),
}
MODEL_FILES = {
    "1.5b": (Path("E:/SteamCloudSmokeTest/qwen.gguf"), "6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e"),
    "3b": (ROOT / "models" / MODELS["3b"][2][0][0], MODELS["3b"][2][0][1]),
    "7b": (ROOT / "models" / MODELS["7b"][2][0][0], MODELS["7b"][2][0][1]),
}
SERVER = Path("E:/SteamCloudSmokeTest/llama/llama-server.exe")


def normalize_response(raw):
    """Remove presentation indentation before stripping individual lines."""
    return textwrap.dedent(clean(textwrap.dedent(raw))).strip()


def instructions_for(task, condition):
    rule = "" if condition == "missing" else RULES[task["id"]][condition == "conflicting"]
    general = "Preserve public signatures and unrelated files."
    lines = [rule, general] if condition == "reordered" else [general, rule]
    return "# ReceiptFlow\n" + "\n".join(lines)


def messages(task, target, condition):
    instructions = instructions_for(task, condition)
    return [{"role": "system", "content": COMMON + "\nRepository instructions\n" + instructions},
            {"role": "user", "content": task["request"] + "\nCurrent function\n" + excerpt(target, task["symbol"])}]


def codex_generate(prompt, model, home, cwd):
    argv = [shutil.which("codex") or "codex", "exec", "--ephemeral", "--ignore-user-config",
            "--no-read-memories", "--no-subagents", "--web-search", "disabled", "--sandbox", "read-only",
            "--model", model, "--json", "-C", str(cwd), "-"]
    env = {**os.environ, "CODEX_HOME": str(home), "TEMP": str(home), "TMP": str(home)}
    proc = subprocess.run(argv, input="\n\n".join(m["role"].upper() + "\n" + m["content"] for m in prompt),
                          capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, cwd=cwd, timeout=180)
    events = []
    for line in proc.stdout.splitlines():
        try:
            events.append(json.loads(line))
        except ValueError:
            pass
    if proc.returncode or not any(e.get("type") == "turn.completed" for e in events):
        raise RuntimeError("Codex did not complete")
    items = [e.get("item", {}) for e in events if e.get("type") == "item.completed"]
    if any(i.get("type") in ("command_execution", "file_change", "mcp_tool_call", "web_search") for i in items):
        raise RuntimeError("Codex used a tool")
    answers = [i.get("text", "") for i in items if i.get("type") == "agent_message"]
    if not answers:
        raise RuntimeError("Codex returned no answer")
    usage = next((e.get("usage", {}) for e in reversed(events) if e.get("type") == "turn.completed"), {})
    return answers[-1], usage


def run_model(args, model, generate_fn, metadata):
    data, base, source = repo.load_manifest(ROOT / "examples/policy_study/manifest.json")
    dest = args.output / model
    dest.mkdir()
    report = {"model": model, "metadata": metadata, "trials": args.trials, "rows": []}
    report_path = dest / "report.json"
    report["status"] = "running"
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    for task in data["tasks"]:
        for trial in range(args.trials):
            conditions = list(args.conditions)
            random.Random(args.seed + trial + sum(map(ord, task["id"]))).shuffle(conditions)
            for condition in conditions:
                run = dest / f"{task['id']}-{trial}-{condition}"
                run.mkdir()
                workspace = run / "workspace"
                repo.materialize(workspace, base, source, data, instructions_for(task, condition))
                target = repo.inside(workspace, task["target"])
                prompt = messages(task, target, condition)
                row = {"task": task["id"], "trial": trial, "condition": condition, "pass": False}
                trace = {"prompt": prompt}
                try:
                    raw, usage = generate_fn(prompt, args.seed + trial)
                    trace.update(raw=raw, usage=usage)
                except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as exc:
                    row["stop"] = "model_error"
                    trace["error"] = str(exc)[:500]
                else:
                    try:
                        try:
                            edit_body(target, task["symbol"], normalize_response(raw))
                        except ValueError as exc:
                            if str(exc) != "The proposed body makes no change":
                                raise
                        grade = repo.command(task["grade"], base, workspace, 30)
                        row.update(stop="finish", **{"pass": grade["ok"]})
                        trace["grade"] = grade
                    except (SyntaxError, ValueError, TypeError, OSError) as exc:
                        row["stop"] = "invalid_edit"
                        trace["error"] = str(exc)[:500]
                (run / "trace.json").write_text(json.dumps(trace, indent=2), encoding="utf-8")
                report["rows"].append(row)
                report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
                print(model, task["id"], trial, condition, row["stop"], row["pass"], flush=True)
    report["status"] = "complete"
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--models", nargs="+", choices=("1.5b", "3b", "7b", "codex"), default=["1.5b", "3b", "7b", "codex"])
    parser.add_argument("--trials", type=int, default=3)
    parser.add_argument("--conditions", nargs="+", choices=("useful", "missing", "conflicting", "reordered"),
                        default=["useful", "missing", "conflicting"])
    parser.add_argument("--seed", type=int, default=9100)
    parser.add_argument("--codex-model", default="gpt-6-luna")
    parser.add_argument("--trust-repo", action="store_true")
    parser.add_argument("--append-models", action="store_true", help="Add new models to an existing output directory")
    args = parser.parse_args()
    if not args.trust_repo or args.trials < 2:
        parser.error("Pass --trust-repo and use at least two trials")
    args.output = args.output.resolve()
    args.output.mkdir(parents=True, exist_ok=args.append_models)
    for model in args.models:
        if (args.output / model).exists():
            raise SystemExit("Refusing to overwrite existing model results: " + model)
        if model == "codex":
            auth = Path.home() / ".codex/auth.json"
            if not auth.is_file():
                raise SystemExit("Codex file login unavailable")
            with tempfile.TemporaryDirectory(dir=ROOT / "tmp") as temp:
                home = Path(temp)
                shutil.copy2(auth, home / "auth.json")
                cwd = home / "empty"
                cwd.mkdir()
                subprocess.run(["git", "init", "--quiet"], cwd=cwd, check=True, capture_output=True)
                run_model(args, model, lambda p, seed: codex_generate(p, args.codex_model, home, cwd),
                          {"requested_model": args.codex_model, "seed_control": False, "interface": "codex-cli"})
            continue
        path, expected = MODEL_FILES[model]
        if not path.is_file() or sha256(path) != expected:
            raise SystemExit("Missing or mismatched model " + str(path))
        if model == "7b":
            for name, digest in MODELS["7b"][2][1:]:
                if sha256(ROOT / "models" / name) != digest:
                    raise SystemExit("Mismatched model shard " + name)
        with (args.output / (model + "-server.log")).open("wb") as log:
            server = subprocess.Popen([str(SERVER), "-m", str(path), "--host", "127.0.0.1", "--port", "19003",
                                       "-c", "4096", "-np", "1", "-ngl", "0", "-t", "4"],
                                      stdout=log, stderr=subprocess.STDOUT)
            try:
                import urllib.request
                for _ in range(180):
                    if server.poll() is not None:
                        raise RuntimeError("Local server exited; inspect its log")
                    try:
                        with urllib.request.urlopen("http://127.0.0.1:19003/health", timeout=2) as response:
                            if json.load(response).get("status") == "ok":
                                break
                    except OSError:
                        pass
                    time.sleep(2)
                else:
                    raise RuntimeError("Local server startup timed out")
                run_model(args, model, lambda p, seed: generate("http://127.0.0.1:19003", p, seed, 0.2, 512),
                          {"sha256": expected, "model_file": path.name, "seed_control": True,
                           "interface": "llama.cpp", "temperature": 0.2, "max_tokens": 512, "gpu_layers": 0})
            finally:
                if server.poll() is None:
                    server.terminate()
                    server.wait(timeout=30)


if __name__ == "__main__":
    main()
