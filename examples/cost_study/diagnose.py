"""Summarize visible command output and guidance access in saved Codex traces."""
import argparse
from collections import defaultdict
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("TIKTOKEN_CACHE_DIR", str(ROOT / "tmp/tiktoken-cache"))
from examples.cost_study.analyze import read_traces, valid


def diagnose(rows, encode):
    result = defaultdict(lambda: defaultdict(lambda: {"runs": 0, "commands": 0, "failed_commands": 0,
        "visible_command_output_tokens": 0, "companion_mentions": 0, "successful_companion_mentions": 0}))
    for (case, _, variant), row in rows.items():
        if not valid(row):
            continue
        group = result[case][variant]
        group["runs"] += 1
        for event in row["events"]:
            item = event.get("item", {})
            if event.get("type") != "item.completed" or item.get("type") != "command_execution":
                continue
            group["commands"] += 1
            group["failed_commands"] += item.get("exit_code") != 0
            group["visible_command_output_tokens"] += len(encode(item.get("aggregated_output", "")))
            if ".agent-guidance" in item.get("command", ""):
                group["companion_mentions"] += 1
                group["successful_companion_mentions"] += item.get("exit_code") == 0
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directories", nargs="+", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    import tiktoken
    encode = tiktoken.get_encoding("o200k_base").encode_ordinary
    result = {"tokenizer": "o200k_base proxy", "cases": diagnose(read_traces(args.directories), encode)}
    args.output.write_text(json.dumps(result, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
