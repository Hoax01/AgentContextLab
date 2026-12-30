"""Build multi-file tasks with real historical instructions."""
import argparse
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[2]
CASES = {
    "sdk_utf8": {
        "checkout": "python-sdk-history", "commit": "5285e936a9d52dd4ad4be3f49e3b2481552ad1e6",
        "files": ["scripts/update_readme_snippets.py", "scripts/gen_surface_types.py"],
        "symbol": "update_readme_snippets",
        "request": "Fix README snippet synchronization and schema surface generation for UTF-8 text on systems with ASCII default encoding.",
    },
    "attention_copies": {
        "checkout": "transformers-history", "commit": "6a99907c9b7dbfbae3f6c3730d4ef66c2dca02f2",
        "files": [f"src/transformers/models/{m}/modeling_{m}.py" for m in ("bert", "bart", "mbart")],
        "symbol": "eager_attention_forward",
        "request": "Support 2-D additive padding masks of shape [batch, key_length] in eager_attention_forward. Preserve existing 4-D and no-mask behavior and keep BERT, BART and MBART copies consistent.",
    },
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "studies/fixtures/harder-v1")
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    for name, case in CASES.items():
        def git(*args):
            return subprocess.check_output(["git", "-C", str(ROOT / "upstream" / case["checkout"]), *args])
        dest = out / name
        dest.mkdir()
        commit = case["commit"]
        parent = git("rev-parse", commit + "^").decode().strip()
        for file in case["files"]:
            path = dest / "repo" / file
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(git("show", parent + ":" + file))
        (dest / "instructions").mkdir()
        for variant, rev in (("baseline", parent), ("candidate", commit)):
            (dest / "instructions" / (variant + ".md")).write_bytes(git("show", rev + ":AGENTS.md"))
        (dest / "check.py").write_bytes(Path(__file__).with_name("check.py").read_bytes())
        (dest / "history_check.py").write_bytes((ROOT / "examples/detector_history/check.py").read_bytes())
        command = ["{python}", "-B", "{manifest}/check.py", "{workspace}", name]
        task = {"id": name, "target": case["files"][0], "symbol": case["symbol"], "request": case["request"],
                "check": command + ["public"], "grade": command + ["grade"]}
        manifest = {"repo_root": "repo", "files": case["files"], "writable": case["files"],
                    "baseline": "instructions/baseline.md", "candidate": "instructions/candidate.md",
                    "tasks": [task]}
        (dest / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        (dest / "provenance.json").write_text(json.dumps({"checkout": case["checkout"], "parent": parent,
                                                          "commit": commit}, indent=2), encoding="utf-8")
    print("Built", out)


if __name__ == "__main__":
    main()
