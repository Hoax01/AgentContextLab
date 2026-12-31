"""Run isolated Codex sessions on full snapshots with matched instruction variants."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import random
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from examples.full_study.grade import grade, prepare

VARIANTS = ("baseline", "aa", "reordered", "expanded")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def git(workspace, *args):
    env = {**os.environ, "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
           "GIT_AUTHOR_NAME": "Local study", "GIT_AUTHOR_EMAIL": "study@localhost",
           "GIT_COMMITTER_NAME": "Local study", "GIT_COMMITTER_EMAIL": "study@localhost"}
    return subprocess.check_output(["git", "-c", "core.autocrlf=true", "-c", "core.hooksPath=" + os.devnull,
                                    *args], cwd=workspace, env=env, stderr=subprocess.STDOUT, timeout=120)


def run_one(case, variant, trial, dest, home, model, timeout, instruction_path=None, companion=None):
    meta = json.loads((case / "case.json").read_text(encoding="utf-8-sig"))
    dest.mkdir(parents=True, exist_ok=False)
    workspace = dest / "repo"
    shutil.copytree(case / "base", workspace)
    instruction_path = instruction_path or case / (variant + ".md")
    shutil.copyfile(instruction_path, workspace / "AGENTS.md")
    if not (workspace / ".git").is_dir():
        raise RuntimeError("Run prepare_git.py on the fixtures first")
    if companion is not None:
        guidance = workspace / ".agent-guidance/full.md"
        if guidance.exists():
            raise ValueError("Companion guidance already exists")
        guidance.parent.mkdir(exist_ok=True)
        shutil.copyfile(companion, guidance)
        git(workspace, "add", "--force", "--", ".agent-guidance/full.md")
    git(workspace, "add", "--", "AGENTS.md")
    git(workspace, "commit", "--quiet", "--amend", "--no-edit")
    tmp = workspace / ".study-tmp"
    tmp.mkdir()
    with (workspace / ".git/info/exclude").open("a", encoding="utf-8") as f:
        f.write("\n.study-tmp/\n")
    sdk = meta["repo"] == "python-sdk-history"
    environment = {"python-sdk-history": "env-sdk", "openai-python-history": "env-openai",
                   "pydantic-history": "env-pydantic"}[meta["repo"]]
    venv = ROOT / "tmp" / environment
    paths = [workspace / "src", workspace]
    if sdk:
        paths.insert(0, workspace / "src/mcp-types")
    env = {**os.environ, "CODEX_HOME": str(home), "TEMP": str(tmp), "TMP": str(tmp),
           "PYTHONPATH": os.pathsep.join(map(str, paths)), "PYTHONDONTWRITEBYTECODE": "1",
           "PATH": str(venv / "Scripts") + os.pathsep + str(ROOT / "tmp/tools") + os.pathsep + os.environ.get("PATH", ""),
           "UV_CACHE_DIR": str(ROOT / "tmp/uv-cache")}
    prompt = meta["prompt"] + "\nWork within this repository. A local Python test environment is on PATH. Run relevant checks where practical."
    argv = [shutil.which("codex") or "codex", "exec", "--ephemeral", "--ignore-user-config", "--no-read-memories",
            "--no-subagents", "--web-search", "disabled", "--sandbox", "workspace-write", "--config",
            'windows.sandbox="unelevated"', "--model", model, "--json", "-C", str(workspace), "-"]
    start = time.monotonic()
    events, stderr, error, finished = [], "", None, False
    try:
        proc = subprocess.run(argv, input=prompt, cwd=workspace, env=env, capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=timeout)
        stderr = proc.stderr[-5000:]
        for line in proc.stdout.splitlines():
            try:
                event = json.loads(line)
            except ValueError:
                continue
            if event.get("type") in ("turn.completed", "turn.failed", "error", "item.completed", "item.started"):
                events.append(event)
        commands = [e["item"] for e in events if e.get("type") == "item.completed"
                    and e.get("item", {}).get("type") == "command_execution"]
        finished = proc.returncode == 0 and any(e.get("type") == "turn.completed" for e in events)
        if commands and all(c.get("exit_code") is None for c in commands):
            finished = False
        if not finished:
            error = stderr or "Codex did not complete"
    except (OSError, subprocess.TimeoutExpired) as exc:
        error = str(exc)[:1000]
    elapsed = round(time.monotonic() - start, 2)
    # Remove only our own temporary files before grading and inspecting the diff.
    shutil.rmtree(tmp, ignore_errors=True)
    diff = git(workspace, "diff", "--stat", "HEAD").decode("utf-8", errors="replace")
    status = git(workspace, "status", "--porcelain").decode("utf-8", errors="replace")
    result = grade(case, workspace) if finished else {"pass": False, "returncode": None, "output": "Agent incomplete"}
    usage = next((e.get("usage", {}) for e in reversed(events) if e.get("type") == "turn.completed"), {})
    trace = {"case": case.name, "variant": variant, "trial": trial, "model": model, "finished": finished,
             "seconds": elapsed, "instruction_sha256": digest(instruction_path), "usage": usage,
             "grade": result, "events": events, "stderr": stderr, "error": error, "diff_stat": diff,
             "git_status": status}
    (dest / "trace.json").write_text(json.dumps(trace, indent=2), encoding="utf-8")
    return {k: trace[k] for k in ("case", "variant", "trial", "finished", "seconds", "instruction_sha256", "usage")} | {
        "pass": result["pass"], "grade_code": result["returncode"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixtures", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--cases", nargs="+")
    parser.add_argument("--trials", type=int, default=3)
    parser.add_argument("--model", default="gpt-6-luna")
    parser.add_argument("--timeout", type=int, default=1200)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--trust-repo", action="store_true")
    args = parser.parse_args()
    if not args.trust_repo or args.trials < 2:
        parser.error("Pass --trust-repo and at least two trials")
    fixtures, out = args.fixtures.resolve(), args.output.resolve()
    out.mkdir(parents=True, exist_ok=args.resume)
    cases = sorted(p for p in fixtures.iterdir() if (p / "case.json").is_file())
    if args.cases:
        cases = [p for p in cases if p.name in args.cases]
        if len(cases) != len(set(args.cases)):
            parser.error("Unknown case")
    schedule = [(case, trial, variant) for case in cases for trial in range(args.trials) for variant in VARIANTS]
    random.Random(8128).shuffle(schedule)
    auth = Path.home() / ".codex/auth.json"
    if not auth.is_file():
        raise SystemExit("Codex file login required")
    with tempfile.TemporaryDirectory(dir=ROOT / "tmp") as temp:
        home = Path(temp)
        shutil.copy2(auth, home / "auth.json")
        for case, trial, variant in schedule:
            dest = out / f"{case.name}-{trial}-{variant}"
            if (dest / "trace.json").is_file() and args.resume:
                continue
            if dest.exists():
                raise SystemExit("Incomplete output requires inspection: " + str(dest))
            result = run_one(case, variant, trial, dest, home, args.model, args.timeout)
            print(result["case"], trial, variant, "finished=" + str(result["finished"]), "pass=" + str(result["pass"]), flush=True)
            rows = [json.loads(p.read_text(encoding="utf-8")) for p in out.glob("*/trace.json")]
            summary = [{k: r[k] for k in ("case", "trial", "variant", "finished", "seconds", "instruction_sha256", "usage")} |
                       {"pass": r["grade"]["pass"], "grade_code": r["grade"]["returncode"]} for r in rows]
            (out / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
