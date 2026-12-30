"""Run the direct editor with the same current specification visible to Codex."""
import hashlib
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from examples.direct_study import run as direct

original_excerpt = direct.excerpt
original_write = direct.write_json


def excerpt_with_spec(path, symbol):
    for parent in path.parents:
        spec = parent / "docs/current-behavior.md"
        if spec.is_file():
            return original_excerpt(path, symbol) + "\nCurrent specification\n" + spec.read_text(encoding="utf-8")
        if (parent / "AGENTS.md").is_file():
            break
    raise ValueError("Current specification missing")


def write(path, data):
    if path.name == "report.json":
        data["four_wrapper_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    original_write(path, data)


if __name__ == "__main__":
    direct.excerpt = excerpt_with_spec
    direct.write_json = write
    direct.main()
