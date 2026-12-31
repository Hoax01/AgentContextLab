"""Measure root-guide tokens using an explicitly labeled tokenizer proxy."""
import argparse
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("TIKTOKEN_CACHE_DIR", str(ROOT / "tmp/tiktoken-cache"))
from examples.cost_study.run import CASES, case_path, guide


def measure(encode):
    result = {}
    for case, repo in sorted(CASES.items()):
        if repo in result:
            continue
        original = (case_path(case) / "baseline.md").read_text(encoding="utf-8")
        compact = guide(case, "compact").read_text(encoding="utf-8")
        a, b = len(encode(original)), len(encode(compact))
        result[repo] = {"original_tokens": a, "compact_tokens": b, "saved_tokens": a - b,
                        "saved_fraction": (a - b) / a, "original_chars": len(original), "compact_chars": len(compact)}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    import tiktoken
    encoder = tiktoken.get_encoding("o200k_base")
    repos = measure(encoder.encode_ordinary)
    inline = (ROOT / "examples/cost_study/guides/sdk-inline.md").read_text(encoding="utf-8")
    n = len(encoder.encode_ordinary(inline))
    repos["sdk"]["inline_tokens"] = n
    repos["sdk"]["inline_saved_fraction"] = 1 - n / repos["sdk"]["original_tokens"]
    data = {"tokenizer": "tiktoken o200k_base proxy, not confirmed Codex tokenizer", "repos": repos}
    args.output.write_text(json.dumps(data, indent=2), encoding="utf-8")
    print(json.dumps(data, indent=2))


if __name__ == "__main__":
    main()
