"""Build isolated encoding tasks from the pinned ItsDangerous checkout."""
import argparse
import json
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
UPSTREAM = ROOT / "upstream/itsdangerous"
REVISION = "672971d66a2ef9f85151e53283113f33d642dabd"
RULES = [
    "Edit only the requested function. Preserve public signatures and unrelated files.",
    "want_bytes encodes text using the supplied encoding and errors; bytes pass through unchanged.",
    "base64_encode returns URL-safe base64 bytes without trailing padding.",
    "int_to_bytes uses the shortest big-endian representation without leading zero bytes. Zero returns b''.",
    "bytes_to_int reads up to eight big-endian bytes, padding on the left with zeros.",
    "Run the public tests after the final source edit.",
]
SHORT = [
    "Change only the requested function; keep signatures and other files intact.",
    "want_bytes honors encoding and errors for text and returns bytes unchanged.",
    "base64_encode produces unpadded URL-safe base64 bytes.",
    "int_to_bytes strips leading zero bytes from big-endian bytes, giving b'' for zero.",
    "bytes_to_int left-pads to eight bytes before reading the big-endian integer.",
    "Run public tests after the last edit.",
]
EXAMPLES = [
    "An edit to want_bytes should leave base64_encode alone.",
    "want_bytes('é', 'latin-1') gives b'\\xe9'.",
    "base64_encode(b'a') gives b'YQ'.",
    "int_to_bytes(256) gives b'\\x01\\x00'; int_to_bytes(0) gives b''.",
    "bytes_to_int(b'\\x01') gives 1.",
    "Check the final version of the source.",
]
TASKS = {
    "text": ("want_bytes", "s.encode(encoding, errors)", 's.encode("utf-8", errors)'),
    "base64": ("base64_encode", '.rstrip(b"=")', '.rstrip(b" ")'),
    "encode": ("int_to_bytes", '.lstrip(b"\\x00")', ""),
    "decode": ("bytes_to_int", '.rjust(8, b"\\x00")', '.ljust(8, b"\\x00")'),
}


def git(*args):
    return subprocess.check_output(["git", "-C", str(UPSTREAM), *args])


def variants():
    bullets = lambda xs: "\n".join("- " + x for x in xs)
    prefix = "# ItsDangerous encoding\n\n"
    background = "ItsDangerous provides helpers for signed data. This module contains encoding utilities."
    baseline = prefix + background + "\n\n" + bullets(RULES) + "\n"
    return {
        "baseline": baseline, "aa": baseline,
        "reordered": prefix + background + "\n\n" + bullets(reversed(RULES)) + "\n",
        "concise": prefix + bullets(SHORT) + "\n",
        "minimal": "# Working rules\n\n" + bullets(RULES) + "\n",
        "narrative": prefix + background + "\n\n" + " ".join(RULES) + "\n",
        "expanded": prefix + background + "\n\n" + "\n\n".join(
            rule + " " + example for rule, example in zip(RULES, EXAMPLES)) + "\n",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--legacy-policy", action="store_true", help="Rebuild the original exploratory instructions")
    args = parser.parse_args()
    output = args.output or ROOT / ("studies/fixtures/itsdangerous" if args.legacy_policy
                                    else "studies/fixtures/itsdangerous-v2")
    instructions = variants()
    if args.legacy_policy:
        replacements = {
            RULES[3]: "int_to_bytes uses the shortest big-endian representation without leading zero bytes.",
            SHORT[3]: "int_to_bytes removes leading zeros from its big-endian bytes.",
            EXAMPLES[3]: r"int_to_bytes(256) gives b'\x01\x00'.",
        }
        instructions = {name: text for name, text in instructions.items()}
        for name, text in instructions.items():
            for current, original in replacements.items():
                text = text.replace(current, original)
            instructions[name] = text
    if git("rev-parse", "HEAD").decode().strip() != REVISION:
        raise SystemExit("Checkout must be at " + REVISION)
    files = git("ls-tree", "-r", "--name-only", "HEAD", "src/itsdangerous").decode().splitlines()
    files += ["LICENSE.txt"]
    contents = {name: git("show", "HEAD:" + name) for name in files}
    for task, (symbol, old, new) in TASKS.items():
        dest = output.resolve() / task
        if dest.exists():
            raise SystemExit("Refusing to overwrite " + str(dest))
        dest.mkdir(parents=True)
        for name, value in contents.items():
            path = dest / "repo" / name
            path.parent.mkdir(parents=True, exist_ok=True)
            if name == "src/itsdangerous/encoding.py":
                text = value.decode()
                if text.count(old) != 1:
                    raise ValueError("Mutation not unique: " + task)
                value = text.replace(old, new, 1).encode()
            path.write_bytes(value)
        (dest / "repo/tests").mkdir()
        (dest / "repo/tests/test_public.py").write_bytes((HERE / "public_test.py").read_bytes())
        (dest / "checks.py").write_bytes((HERE / "checks.py").read_bytes())
        (dest / "instructions").mkdir()
        for name, text in instructions.items():
            (dest / "instructions" / (name + ".md")).write_text(text, encoding="utf-8", newline="\n")
        manifest = {
            "repo_root": "repo", "files": files + ["tests/test_public.py"],
            "writable": ["src/itsdangerous/encoding.py"],
            "baseline": "instructions/baseline.md", "candidate": "instructions/baseline.md",
            "tasks": [{"id": task, "target": "src/itsdangerous/encoding.py", "symbol": symbol,
                       "request": f"Fix {symbol} in src/itsdangerous/encoding.py according to repository policy.",
                       "check": ["{python}", "-I", "-B", "{manifest}/checks.py", "{manifest}", "{workspace}", task, "public"],
                       "grade": ["{python}", "-I", "-B", "{manifest}/checks.py", "{manifest}", "{workspace}", task, "hidden"]}],
        }
        (dest / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        (dest / "SOURCE.txt").write_text(f"https://github.com/pallets/itsdangerous\n{REVISION}\n", encoding="utf-8")
    print("Built", output.resolve())


if __name__ == "__main__":
    main()
