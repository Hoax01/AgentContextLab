"""Create history-free Git indexes from upstream trees without per-file staging."""
import argparse
import json
import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[2]


def prepare(case):
    meta = json.loads((case / "case.json").read_text(encoding="utf-8-sig"))
    upstream = ROOT / "upstream" / meta["repo"]
    base = case / "base"
    if (base / ".git").exists():
        raise ValueError("Snapshot already has Git metadata")
    env = {**os.environ, "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
           "GIT_AUTHOR_NAME": "Local study", "GIT_AUTHOR_EMAIL": "study@localhost",
           "GIT_COMMITTER_NAME": "Local study", "GIT_COMMITTER_EMAIL": "study@localhost"}

    def git(cwd, *args, data=None):
        return subprocess.check_output(["git", "-c", "core.autocrlf=false", "-c", "core.hooksPath=" + os.devnull,
                                        *args], cwd=cwd, env=env, input=data, stderr=subprocess.PIPE, timeout=900)

    tree = git(upstream, "rev-parse", meta["parent"] + "^{tree}").strip()
    pack = git(upstream, "pack-objects", "--stdout", "--revs", data=tree + b"\n")
    git(base, "init", "--quiet", "--initial-branch=study")
    git(base, "index-pack", "--stdin", data=pack)
    commit = git(base, "commit-tree", tree.decode(), "-m", "Study snapshot").strip()
    git(base, "update-ref", "refs/heads/study", commit.decode())
    git(base, "read-tree", "HEAD")
    print(case.name, "prepared", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixtures", type=Path)
    args = parser.parse_args()
    for case in sorted(args.fixtures.resolve().iterdir()):
        if (case / "case.json").is_file():
            prepare(case)


if __name__ == "__main__":
    main()
