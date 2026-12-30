"""Build reproducible seeded tasks from a pinned, BSD-licensed Click checkout."""
import argparse
import json
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
UPSTREAM = ROOT / "upstream/click"
REVISION = "fb0a8e1a6283e5267478120a6cc0a01909fff3b0"
POLICY = [
    "Change only the requested source definition. Preserve public signatures and unrelated files.",
    "measure_table takes the maximum visible width per column, ignoring ANSI styling. Empty input returns ().",
    "iter_rows pads each row with empty strings up to col_count and never truncates longer rows.",
    "wrap_text does not split long words or hyphenated words. With preserve_paragraphs=True, retain paragraph breaks.",
    "HelpFormatter.write_usage trims trailing spaces from the usage line when args is empty.",
    "Run the public tests after the final source edit.",
]
SHORT = [
    "Edit only the requested definition; preserve signatures and unrelated files.",
    "measure_table returns per-column maximum visible widths, ignoring ANSI styling; empty input gives ().",
    "iter_rows pads with empty strings to col_count without truncating rows.",
    "wrap_text keeps long and hyphenated words intact and preserves paragraph breaks when requested.",
    "For empty args, HelpFormatter.write_usage trims trailing spaces from the usage line.",
    "Run public tests after the last source edit.",
]
EXAMPLES = [
    "A measure_table fix should leave iter_rows unchanged.",
    "Widths for [('long',), ('a',)] are (4,).",
    "A one-cell row with col_count=3 gains two empty cells.",
    "A ten-character word remains intact even at width=4.",
    "An empty args value produces 'Usage: prog\\n' for prog='prog' with the default prefix.",
    "The final check follows the last edit.",
]
TASKS = {
    "measure": ("measure_table", "max(widths.get(idx, 0), term_len(col))", "term_len(col)"),
    "rows": ("iter_rows", 'row + ("",) * (col_count - len(row))', 'row + ("",) * 1'),
    "wrap": ("wrap_text", "break_long_words=False", "break_long_words=True"),
    "usage": ("HelpFormatter.write_usage", 'self.write(usage_prefix.rstrip(" "))', "self.write(usage_prefix)"),
}


def git(*args):
    return subprocess.check_output(["git", "-C", str(UPSTREAM), *args])


def variants():
    bullets = lambda xs: "\n".join("- " + x for x in xs)
    background = "Click provides command-line parsing and help formatting. The formatting module contains the table and help helpers."
    prefix = "# Click formatting\n\n"
    baseline = prefix + background + "\n\n" + bullets(POLICY) + "\n"
    return {"baseline": baseline, "aa": baseline,
            "reordered": prefix + background + "\n\n" + bullets(reversed(POLICY)) + "\n",
            "concise": prefix + bullets(SHORT) + "\n",
            "minimal": "# Working rules\n\n" + bullets(POLICY) + "\n",
            "narrative": prefix + background + "\n\n" + " ".join(POLICY) + "\n",
            "expanded": prefix + background + "\n\n" + "\n\n".join(
                p + " " + e for p, e in zip(POLICY, EXAMPLES)) + "\n"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "studies/fixtures/click")
    args = parser.parse_args()
    if git("rev-parse", "HEAD").decode().strip() != REVISION:
        raise SystemExit("Checkout must be at " + REVISION)
    files = git("ls-tree", "-r", "--name-only", "HEAD", "src/click").decode().splitlines()
    files += ["LICENSE.txt"]
    content = {name: git("show", "HEAD:" + name) for name in files}
    for task, (symbol, old, new) in TASKS.items():
        dest = args.output.resolve() / task
        if dest.exists():
            raise SystemExit("Refusing to overwrite " + str(dest))
        dest.mkdir(parents=True)
        for name, value in content.items():
            path = dest / "repo" / name
            path.parent.mkdir(parents=True, exist_ok=True)
            if name == "src/click/formatting.py":
                text = value.decode("utf-8")
                if text.count(old) != 1:
                    raise ValueError("Mutation not unique: " + task)
                value = text.replace(old, new, 1).encode()
            path.write_bytes(value)
        (dest / "repo/tests").mkdir()
        (dest / "repo/tests/test_public.py").write_bytes((HERE / "public_test.py").read_bytes())
        fileset = files + ["tests/test_public.py"]
        (dest / "checks.py").write_bytes((HERE / "checks.py").read_bytes())
        (dest / "instructions").mkdir()
        for name, text in variants().items():
            (dest / "instructions" / (name + ".md")).write_text(text, encoding="utf-8", newline="\n")
        manifest = {"repo_root": "repo", "files": fileset, "writable": ["src/click/formatting.py"],
                    "baseline": "instructions/baseline.md", "candidate": "instructions/baseline.md",
                    "tasks": [{"id": task, "target": "src/click/formatting.py", "symbol": symbol,
                               "request": f"Fix {symbol} in src/click/formatting.py according to repository policy.",
                               "check": ["{python}", "-I", "-B", "{manifest}/checks.py", "{manifest}", "{workspace}", task, "public"],
                               "grade": ["{python}", "-I", "-B", "{manifest}/checks.py", "{manifest}", "{workspace}", task, "hidden"]}]}
        (dest / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        (dest / "SOURCE.txt").write_text(f"https://github.com/pallets/click\n{REVISION}\n", encoding="utf-8")
    print("Built", args.output.resolve())


if __name__ == "__main__":
    main()
