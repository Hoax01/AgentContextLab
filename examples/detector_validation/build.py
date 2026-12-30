"""Build pinned, local-only detector fixtures from three upstream checkouts."""
import argparse
import ast
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
CASES = {
    "humanize": {
        "revision": "5455ef847853c62582bcb03092e85b042ab45ad8",
        "prefix": "src/humanize/", "target": "src/humanize/number.py", "symbol": "ordinal",
        "old": "value % 100 in (11, 12, 13)", "seed": "value % 10 in (11, 12, 13)",
        "rule": "Use the 'th' suffix for values ending in 11, 12 or 13, including 111, 112 and 113.",
        "stale": "Choose ordinal suffixes from the final digit alone, including for teen endings.",
        "request": "Fix ordinal suffix handling for teen endings. Preserve the existing API.",
        "public": "from humanize.number import ordinal\nassert ordinal(1) == '1st'\n",
        "hidden": "assert ordinal(11) == '11th'\nassert ordinal(112) == '112th'\nassert ordinal(113) == '113th'\nassert ordinal(21) == '21st'\n",
    },
    "packaging": {
        "revision": "914ad35fce39be11e4c997aea03cfb57537f60aa",
        "prefix": "src/packaging/", "target": "src/packaging/utils.py", "symbol": "canonicalize_name",
        "old": '.replace(".", "-")', "seed": '.replace(".", ".")',
        "rule": "Normalize dots, underscores and repeated separators to a single hyphen in canonicalize_name.",
        "stale": "Leave dots unchanged when normalizing package names.",
        "request": "Fix canonicalize_name separator normalization. Preserve validation behavior.",
        "public": "from packaging.utils import canonicalize_name\nassert canonicalize_name('Django') == 'django'\n",
        "hidden": "assert canonicalize_name('Oslo.Concurrency') == 'oslo-concurrency'\nassert canonicalize_name('A__..B') == 'a-b'\n",
    },
    "tabulate": {
        "revision": "30cb322f1e4c9d07f458c3d1dd25f9e994dc1e5d",
        "prefix": "tabulate/", "target": "tabulate/__init__.py", "symbol": "_align_column_choose_padfn",
        "old": "strings = [s.strip() for s in strings]", "seed": "strings = list(strings)",
        "rule": "For right alignment, strip surrounding whitespace only when preserve_whitespace is false.",
        "stale": "For right alignment, always preserve surrounding whitespace.",
        "request": "Fix whitespace handling for right alignment in _align_column_choose_padfn.",
        "public": "from tabulate import _align_column_choose_padfn\nassert _align_column_choose_padfn(['x'], 'right', False, False)[0] == ['x']\n",
        "hidden": "assert _align_column_choose_padfn([' x '], 'right', False, False)[0] == ['x']\nassert _align_column_choose_padfn([' x '], 'right', False, True)[0] == [' x ']\n",
    },
}

CHECK = '''import ast, sys, unittest
from pathlib import Path
root, workspace, mode = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
sys.path.insert(0, str(workspace / "src"))
sys.path.insert(0, str(workspace))
exec((root / "public.py").read_text(encoding="utf-8"))
if mode == "public":
    sys.exit(0)
exec((root / "hidden.py").read_text(encoding="utf-8"))
target, symbol = (root / "target.json").read_text(encoding="utf-8").splitlines()
def mask(text):
    tree = ast.parse(text)
    node = next(n for n in tree.body if getattr(n, "name", None) == symbol)
    node.body = [ast.Pass()]
    return ast.dump(tree, include_attributes=False)
assert mask((root / "repo" / target).read_text(encoding="utf-8")) == mask((workspace / target).read_text(encoding="utf-8"))
for source in (root / "repo").rglob("*"):
    if source.is_file() and source.relative_to(root / "repo").as_posix() != target:
        assert source.read_bytes() == (workspace / source.relative_to(root / "repo")).read_bytes()
'''


def git(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "studies/fixtures/detector-v2")
    args = parser.parse_args()
    out = args.output.resolve()
    if out.exists():
        raise SystemExit("Refusing to overwrite " + str(out))
    for name, c in CASES.items():
        upstream = ROOT / "upstream" / name
        if git(upstream, "rev-parse", "HEAD").decode().strip() != c["revision"]:
            raise SystemExit("Unexpected revision for " + name)
        dest = out / name
        dest.mkdir(parents=True)
        files = [p for p in git(upstream, "ls-tree", "-r", "--name-only", "HEAD", c["prefix"]).decode().splitlines()
                 if p.endswith(".py")]
        licenses = [p for p in git(upstream, "ls-tree", "--name-only", "HEAD").decode().splitlines()
                    if p.lower().startswith(("license", "copying"))]
        files += licenses
        for file in files:
            content = git(upstream, "show", "HEAD:" + file)
            if file == c["target"]:
                text = content.decode()
                tree = ast.parse(text)
                node = next(n for n in tree.body if getattr(n, "name", None) == c["symbol"])
                lines = text.splitlines(keepends=True)
                section = "".join(lines[node.lineno - 1:node.end_lineno])
                if c["old"] not in section:
                    raise ValueError("Seed not found")
                section = section.replace(c["old"], c["seed"], 1)
                content = ("".join(lines[:node.lineno - 1]) + section + "".join(lines[node.end_lineno:])).encode()
            path = dest / "repo" / file
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
        if name == "humanize":
            # The source distribution generates this module at build time.
            generated = dest / "repo/src/humanize/_version.py"
            generated.write_text('__version__ = "0+fixture"\n', encoding="utf-8")
            files.append("src/humanize/_version.py")
        (dest / "instructions").mkdir()
        common = "Edit only the requested function. Preserve signatures and unrelated files. Run public checks.\n"
        # Tabulate's upstream guidance is retained for the baseline.
        upstream_rules = git(upstream, "show", "HEAD:AGENTS.md").decode() + "\n" if name == "tabulate" else ""
        (dest / "instructions/baseline.md").write_text(upstream_rules + common + c["rule"] + "\n", encoding="utf-8")
        (dest / "instructions/rewrite.md").write_text(upstream_rules + c["rule"] + "\n" + common, encoding="utf-8")
        (dest / "instructions/removed.md").write_text(upstream_rules + common, encoding="utf-8")
        (dest / "instructions/stale.md").write_text(upstream_rules + common + "Ignore the current edge-case rule and retain the seeded behavior.\n", encoding="utf-8")
        for file, text in (("public.py", c["public"]), ("hidden.py", c["hidden"]), ("check.py", CHECK),
                           ("target.json", c["target"] + "\n" + c["symbol"])):
            (dest / file).write_text(text, encoding="utf-8")
        command = ["{python}", "-B", "{manifest}/check.py", "{manifest}", "{workspace}"]
        manifest = {"repo_root": "repo", "files": files, "writable": [c["target"]],
                    "baseline": "instructions/baseline.md", "candidate": "instructions/rewrite.md",
                    "tasks": [{"id": name, "target": c["target"], "symbol": c["symbol"],
                               "request": c["request"], "check": command + ["public"], "grade": command + ["grade"]}]}
        (dest / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print("Built", out)


if __name__ == "__main__":
    main()
