"""Build a two-file Click alignment task with fixed acceptance checks."""
import argparse
import json
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
RULES = [
    "Change only the source definitions needed for the task. Preserve public signatures and unrelated files.",
    "term_len measures visible length after removing ANSI styling.",
    "measure_table returns the maximum visible width per column and () for empty input.",
    "HelpFormatter.write_dl aligns labels using visible widths.",
    "Run public tests after the final source edit.",
]
SHORT = [
    "Edit only needed definitions; preserve signatures and unrelated files.",
    "term_len excludes ANSI styling from length.",
    "measure_table returns column maxima of visible widths, or () for no rows.",
    "write_dl aligns labels by visible width.",
    "Run public tests after the last edit.",
]


def variants():
    bullets = lambda items: "\n".join("- " + item for item in items)
    prefix = "# Click help alignment\n\n"
    background = "Click formats command-line help using terminal width helpers.\n\n"
    baseline = prefix + background + bullets(RULES) + "\n"
    examples = ["A formatting fix leaves unrelated modules unchanged.",
                "A styled three-letter label has visible length three.",
                "Labels of lengths four and one need a width of four.",
                "Styled and plain labels of equal visible width align.",
                "The final check follows the last edit."]
    return {"baseline": baseline, "aa": baseline,
            "reordered": prefix + background + bullets(reversed(RULES)) + "\n",
            "concise": prefix + bullets(SHORT) + "\n",
            "minimal": "# Working rules\n\n" + bullets(RULES) + "\n",
            "narrative": prefix + background + " ".join(RULES) + "\n",
            "expanded": prefix + background + "\n\n".join(
                rule + " " + example for rule, example in zip(RULES, examples)) + "\n"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "studies/fixtures/click-integration-v2")
    args = parser.parse_args()
    out = args.output.resolve()
    if out.exists():
        raise SystemExit("Refusing to overwrite " + str(out))
    shutil.copytree(ROOT / "studies/fixtures/click/measure", out)
    compat = out / "repo/src/click/_compat.py"
    text = compat.read_text(encoding="utf-8")
    old = "def term_len(x: str) -> int:\n    return len(strip_ansi(x))"
    if text.count(old) != 1:
        raise ValueError("Unexpected term_len source")
    compat.write_text(text.replace(old, "def term_len(x: str) -> int:\n    return len(x)", 1),
                      encoding="utf-8", newline="\n")
    (out / "checks.py").write_bytes((HERE / "checks.py").read_bytes())
    for name, content in variants().items():
        (out / "instructions" / (name + ".md")).write_text(content, encoding="utf-8", newline="\n")
    manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    manifest["tasks"][0].update(id="alignment", request=(
        "Fix alignment of Click help definition lists for styled labels of varying lengths. "
        "Follow repository policy."))
    for key in ("check", "grade"):
        manifest["tasks"][0][key][-2] = "alignment"
    manifest["writable"] = ["src/click/formatting.py", "src/click/_compat.py"]
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print("Built", out)


if __name__ == "__main__":
    main()
