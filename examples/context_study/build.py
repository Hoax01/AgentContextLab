"""Create a separate Click study varying the amount and placement of reference context."""
import argparse
import ast
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "studies/fixtures/click"


def reference_notes(source):
    tree = ast.parse(source)
    notes = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            candidates = [(node.name, node)]
            if isinstance(node, ast.ClassDef):
                candidates.extend((node.name + "." + child.name, child) for child in node.body
                                  if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)))
            for name, item in candidates:
                doc = ast.get_docstring(item)
                if doc:
                    paragraphs = doc.split("\n\n")
                    kept = []
                    for paragraph in paragraphs:
                        if sum(map(len, kept)) + len(paragraph) > 1200:
                            break
                        kept.append(paragraph.replace("\n", " "))
                    if kept:
                        notes.append(name + " — " + " ".join(kept))
    return notes


def variants(baseline, notes):
    rules = "- " + baseline.split("\n\n- ", 1)[1]
    heading = "# Click formatting\n\n"
    rule_block = "## Working rules\n" + rules
    prose = "## Reference notes\n\n" + "\n\n".join(notes) + "\n"
    flow = "## Reference notes\n\n" + " ".join(notes) + "\n"
    bullets = "## Reference notes\n\n" + "\n".join("- " + n for n in notes) + "\n"
    return {"baseline": baseline, "aa": baseline,
            "concise": "# Click formatting\n\n" + rules,
            "long_flow": heading + rule_block + "\n" + flow,
            "long_bullets": heading + rule_block + "\n" + bullets,
            "long_front": heading + prose + "\n" + rule_block,
            "long_back": heading + rule_block + "\n" + prose}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "studies/fixtures/click-context-v3")
    args = parser.parse_args()
    out = args.output.resolve()
    if out.exists():
        raise SystemExit("Refusing to overwrite " + str(out))
    for task in ("measure", "rows", "wrap", "usage"):
        dest = out / task
        shutil.copytree(SOURCE / task, dest)
        baseline = (dest / "instructions/baseline.md").read_text(encoding="utf-8")
        source = (dest / "repo/src/click/formatting.py").read_text(encoding="utf-8")
        notes = reference_notes(source)
        for name, text in variants(baseline, notes).items():
            (dest / "instructions" / (name + ".md")).write_text(text, encoding="utf-8", newline="\n")
        (dest / "CONTEXT.txt").write_text(
            "Reference notes are excerpts of Click formatting module docstrings.\n"
            "They provide background and add no working rules.\n", encoding="utf-8")
    print("Built", out)


if __name__ == "__main__":
    main()
