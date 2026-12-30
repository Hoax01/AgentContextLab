"""Build local historical replays from pinned Python SDK commits."""
import argparse
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[2]
CASES = {
    "readme_utf8": {
        "repo": "modelcontextprotocol/python-sdk", "checkout": "python-sdk-history",
        "commit": "5285e936a9d52dd4ad4be3f49e3b2481552ad1e6",
        "files": ["scripts/update_readme_snippets.py"], "symbol": "update_readme_snippets",
        "request": "Fix README snippet synchronization when example files contain non-ASCII text.",
    },
    "schema_utf8": {
        "repo": "modelcontextprotocol/python-sdk", "checkout": "python-sdk-history",
        "commit": "5285e936a9d52dd4ad4be3f49e3b2481552ad1e6",
        "files": ["scripts/gen_surface_types.py"], "symbol": "load_pinned",
        "request": "Fix loading pinned schema metadata containing non-ASCII text on systems with ASCII locale defaults.",
    },
    "python_matrix": {
        "repo": "modelcontextprotocol/python-sdk", "checkout": "python-sdk-history",
        "commit": "c4492554da517f93ddd52b072d9c4d07292f1161",
        "files": ["pyproject.toml", ".github/workflows/shared.yml"], "symbol": "python-version",
        "request": "Update the supported Python floor to 3.11 and align the CI Python matrix and install commands with the release's supported versions through 3.15.",
    },
    "transformers_make": {
        "repo": "huggingface/transformers", "checkout": "transformers-history",
        "commit": "6a99907c9b7dbfbae3f6c3730d4ef66c2dca02f2",
        "files": ["Makefile"], "symbol": "fix-repo",
        "request": "Update the Makefile to provide a fix-repo target that runs style and the repository consistency auto-fixes for copied and modular code.",
    },
}


def git(case, *args):
    return subprocess.check_output(["git", "-C", str(ROOT / "upstream" / case["checkout"]), *args])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "studies/fixtures/history-v5")
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    for name, case in CASES.items():
        dest = out / name
        dest.mkdir()
        commit = case["commit"]
        parent = git(case, "rev-parse", commit + "^").decode().strip()
        for file in case["files"]:
            path = dest / "repo" / file
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(git(case, "show", parent + ":" + file))
        (dest / "instructions").mkdir()
        for variant, revision in (("baseline", parent), ("candidate", commit)):
            (dest / "instructions" / (variant + ".md")).write_bytes(git(case, "show", revision + ":AGENTS.md"))
        (dest / "provenance.json").write_text(json.dumps({"repository": case["repo"],
                                                          "parent": parent, "commit": commit}, indent=2), encoding="utf-8")
        (dest / "check.py").write_bytes(Path(__file__).with_name("check.py").read_bytes())
        command = ["{python}", "-B", "{manifest}/check.py", "{workspace}", name]
        task = {"id": name, "target": case["files"][0], "symbol": case["symbol"],
                "request": case["request"], "check": command + ["public"], "grade": command + ["grade"]}
        manifest = {"repo_root": "repo", "files": case["files"], "writable": case["files"],
                    "baseline": "instructions/baseline.md", "candidate": "instructions/candidate.md",
                    "tasks": [task]}
        (dest / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print("Built", out)


if __name__ == "__main__":
    main()
