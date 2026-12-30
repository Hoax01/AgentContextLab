"""Check each grader against the historical parent and fixed source."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from examples.full_study.build import git
from examples.full_study.grade import grade, prepare


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    for case in sorted(args.directory.resolve().iterdir()):
        if not (case / "case.json").is_file():
            continue
        prepare(case)
        meta = json.loads((case / "case.json").read_text(encoding="utf-8-sig"))
        repo = ROOT / "upstream" / meta["repo"]
        with tempfile.TemporaryDirectory(dir=ROOT / "tmp") as tmp:
            workspace = Path(tmp) / "reference"
            shutil.copytree(case / "base", workspace)
            source_dir = "pydantic" if meta["repo"] == "pydantic-history" else "src"
            paths = git(repo, "diff", "--name-only", "--diff-filter=ACM", meta["parent"], meta["fix_commit"], "--", source_dir).decode().splitlines()
            for name in paths:
                path = workspace / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(git(repo, "show", meta["fix_commit"] + ":" + name))
            before, after = grade(case, case / "base"), grade(case, workspace)
            print(case.name, "parent", before["returncode"], "reference", after["returncode"], flush=True)
            if before["returncode"] != 1 or not after["pass"]:
                print(after["output"][-4000:])
                raise SystemExit("Invalid reference or infrastructure")


if __name__ == "__main__":
    main()
