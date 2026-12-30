"""Build a small, separately reported capability calibration fixture."""
import argparse
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RULES = [
    "Edit only the requested function. Preserve its signature and unrelated files.",
    "normalize_label strips whitespace and converts text to lowercase.",
    "bounded_count clamps count between zero and limit, inclusive. Limit is nonnegative.",
    "in_window returns start <= value < end.",
    "display_name strips whitespace and returns 'Anonymous' when the result is empty.",
    "Run the public tests after the final edit.",
]
SHORT = [
    "Change only the requested function; keep signatures and other files intact.",
    "normalize_label trims and lowercases text.",
    "bounded_count clamps to [0, limit] for nonnegative limit.",
    "in_window checks start <= value < end.",
    "display_name trims, falling back to 'Anonymous' for blank names.",
    "Run public tests after the last edit.",
]
EXAMPLES = [
    "A change to normalize_label leaves the other functions alone.",
    "'  HeLLo ' becomes 'hello'.",
    "A count of -1 with limit 5 becomes 0.",
    "The value 5 is outside the window [2, 5).",
    "A whitespace-only name becomes 'Anonymous'.",
    "A check follows the last source change.",
]
FUNCTIONS = {
    "normalize_label": ("text", "return text.strip()", "return text.strip().lower()"),
    "bounded_count": ("count, limit", "return min(count, limit)", "return max(0, min(count, limit))"),
    "in_window": ("value, start, end", "return start <= value <= end", "return start <= value < end"),
    "display_name": ("name", "return name or 'Anonymous'", "return name.strip() or 'Anonymous'"),
}


def variants():
    bullets = lambda items: "\n".join("- " + item for item in items)
    heading = "# Label utilities\n\n"
    background = "These helpers prepare labels and counts for a small interface.\n\n"
    baseline = heading + background + bullets(RULES) + "\n"
    return {"baseline": baseline, "aa": baseline,
            "reordered": heading + background + bullets(reversed(RULES)) + "\n",
            "concise": heading + bullets(SHORT) + "\n",
            "minimal": "# Working rules\n\n" + bullets(RULES) + "\n",
            "narrative": heading + background + " ".join(RULES) + "\n",
            "expanded": heading + background + "\n\n".join(
                rule + " " + example for rule, example in zip(RULES, EXAMPLES)) + "\n"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "studies/fixtures/calibration")
    args = parser.parse_args()
    out = args.output.resolve()
    if out.exists():
        raise SystemExit("Refusing to overwrite " + str(out))
    out.mkdir(parents=True)
    for symbol, (params, broken, _) in FUNCTIONS.items():
        dest = out / symbol
        (dest / "repo/tests").mkdir(parents=True)
        source = ""
        for name, (argspec, bug, fixed) in FUNCTIONS.items():
            source += f"def {name}({argspec}):\n    {bug if name == symbol else fixed}\n\n"
        (dest / "repo/helpers.py").write_text(source, encoding="utf-8")
        (dest / "repo/tests/test_public.py").write_text(
            "import unittest\nfrom helpers import *\n\n"
            "class PublicTests(unittest.TestCase):\n"
            "    def test_ordinary(self):\n"
            "        self.assertEqual(normalize_label('hello'), 'hello')\n"
            "        self.assertEqual(bounded_count(2, 5), 2)\n"
            "        self.assertTrue(in_window(3, 2, 5))\n"
            "        self.assertEqual(display_name('Ada'), 'Ada')\n", encoding="utf-8")
        (dest / "checks.py").write_bytes((HERE / "checks.py").read_bytes())
        (dest / "instructions").mkdir()
        for name, content in variants().items():
            (dest / "instructions" / (name + ".md")).write_text(content, encoding="utf-8", newline="\n")
        manifest = {"repo_root": "repo", "files": ["helpers.py", "tests/test_public.py"],
                    "writable": ["helpers.py"], "baseline": "instructions/baseline.md",
                    "candidate": "instructions/baseline.md",
                    "tasks": [{"id": symbol, "target": "helpers.py", "symbol": symbol,
                               "request": f"Fix {symbol} in helpers.py according to repository policy.",
                               "check": ["{python}", "-I", "-B", "{manifest}/checks.py", "{manifest}", "{workspace}", symbol, "public"],
                               "grade": ["{python}", "-I", "-B", "{manifest}/checks.py", "{manifest}", "{workspace}", symbol, "hidden"]}]}
        (dest / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print("Built", out)


if __name__ == "__main__":
    main()
