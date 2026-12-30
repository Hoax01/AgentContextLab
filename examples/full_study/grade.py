"""Run selected historical regression tests outside the agent workspace."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]


def grade(case, workspace):
    meta = json.loads((case / "case.json").read_text(encoding="utf-8"))
    sdk = meta["repo"] == "python-sdk-history"
    environment = {"python-sdk-history": "env-sdk", "openai-python-history": "env-openai",
                   "pydantic-history": "env-pydantic"}[meta["repo"]]
    python = ROOT / "tmp" / environment / "Scripts/python.exe"
    hidden = workspace / Path(meta["test_file"]).parent / "test_study_hidden.py"
    env = os.environ.copy()
    temp = workspace.parent / "grade-tmp"
    temp.mkdir(exist_ok=True)
    paths = [workspace / "src", workspace, case]
    if sdk:
        paths.insert(0, workspace / "src/mcp-types")
    env.update(PYTHONPATH=os.pathsep.join(map(str, paths)), TEMP=str(temp), TMP=str(temp),
               PYTHONDONTWRITEBYTECODE="1")
    argv = [str(python), "-B", "-m", "pytest", "-c", str(case / "pytest.ini"), "-q",
            "-p", "study_plugin"]
    if meta["repo"] != "openai-python-history" or case.name == "cancellation":
        argv += ["--noconftest"]
    if not sdk:
        argv += ["--asyncio-mode=auto"]
    argv += [str(hidden) + "::" + name for name in meta["tests"]]
    if hidden.exists():
        raise RuntimeError("Hidden test destination already exists")
    hidden.write_bytes((case / "hidden_test.py").read_bytes())
    try:
        p = subprocess.run(argv, cwd=workspace, env=env, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=180)
        return {"pass": p.returncode == 0, "returncode": p.returncode,
                "output": (p.stdout + p.stderr)[-18000:]}
    except subprocess.TimeoutExpired:
        return {"pass": False, "returncode": None, "output": "Grader timeout"}
    finally:
        hidden.unlink(missing_ok=True)


def prepare(case):
    (case / "pytest.ini").write_text("[pytest]\n", encoding="utf-8")
    (case / "study_plugin.py").write_text(
        'import pytest\n@pytest.fixture(scope="session")\ndef anyio_backend():\n    return "asyncio"\n', encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", type=Path)
    parser.add_argument("workspace", type=Path)
    args = parser.parse_args()
    case = args.case.resolve()
    prepare(case)
    result = grade(case, args.workspace.resolve())
    print(json.dumps(result, indent=2))
    return 0 if result["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
