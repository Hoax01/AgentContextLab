"""Build matched context experiments from the pinned task fixtures."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "studies/fixtures"
COMMON = "Edit only the requested function. Preserve its signature and unrelated files. Run public tests after the final edit."

# The four styles express the same task contract. Stale deliberately changes it.
POLICIES = {
    "measure": {
        "source": "click/measure",
        "prescriptive": "Return the maximum visible width for each column of measure_table. Ignore ANSI styling. Return () for no rows.",
        "descriptive": "The measure_table result contains each column's maximum visible width. ANSI styling contributes no width. The result for no rows is ().",
        "prohibitive": "Do not count ANSI styling or return a width different from the largest visible width in its column. Do not return anything but () for no rows.",
        "conditional": "If there are no rows, return (). Otherwise, for each column return the maximum width after ignoring ANSI styling.",
        "stale": "Return the visible width of the last row in measure_table, ignoring ANSI styling. Return () for no rows.",
        "examples": "Rows [('long',), ('x',)] produce (4,). A styled three-letter cell has width 3.",
        "background": "Click builds command-line interfaces. Its formatting module contains terminal help and table helpers. The package also includes option parsing, shell completion and styling utilities.",
    },
    "rows": {
        "source": "click/rows",
        "prescriptive": "Pad each iter_rows row with empty strings to col_count. Preserve rows that already have at least col_count cells.",
        "descriptive": "Each iter_rows output row has max(len(row), col_count) cells. Existing cells remain in order and missing cells are empty strings.",
        "prohibitive": "Do not truncate existing cells or reorder them in iter_rows. Do not leave a row shorter than col_count. Fill missing cells with empty strings.",
        "conditional": "If an iter_rows row is shorter than col_count, append empty strings until it reaches col_count. Otherwise leave it unchanged.",
        "stale": "Make every iter_rows row exactly col_count cells. Pad short rows with empty strings and truncate longer rows.",
        "examples": "A row ('a',) with col_count=3 becomes ('a', '', ''). A three-cell row stays intact when col_count=2.",
        "background": "Click provides command-line parsing. Its formatting module contains help layout functions. Other modules cover parameters, command dispatch and terminal interaction.",
    },
    "text": {
        "source": "itsdangerous-v2/text",
        "prescriptive": "In want_bytes, encode text using the supplied encoding and errors. Return bytes inputs unchanged.",
        "descriptive": "For want_bytes, text is encoded with the supplied encoding and errors. A bytes input is returned unchanged.",
        "prohibitive": "Do not ignore the encoding or errors supplied to want_bytes. Do not copy or re-encode bytes inputs.",
        "conditional": "If want_bytes receives text, encode it with the supplied encoding and errors. If it receives bytes, return the same object.",
        "stale": "Encode text in want_bytes with UTF-8 using the supplied errors, regardless of the encoding argument. Return bytes inputs unchanged.",
        "examples": "want_bytes('é', 'latin-1') produces one byte. Passing bytes returns the original object.",
        "background": "ItsDangerous provides helpers for signing data. Its encoding module contains byte conversion and URL-safe encoding helpers. Other modules cover serializers and signing interfaces.",
    },
    "display_name": {
        "source": "calibration/display_name",
        "prescriptive": "Strip whitespace from display_name and return 'Anonymous' if the result is empty. Preserve capitalization.",
        "descriptive": "A display_name result is trimmed, retains its capitalization, and is 'Anonymous' for blank input.",
        "prohibitive": "Do not change capitalization in display_name. Do not leave surrounding whitespace or return anything but 'Anonymous' for blank input.",
        "conditional": "If display_name is blank after stripping whitespace, return 'Anonymous'. Otherwise return the stripped name with its capitalization intact.",
        "stale": "Strip and lowercase display_name, returning 'Anonymous' if the result is empty.",
        "examples": "A name ' Ada ' becomes 'Ada'. A whitespace-only name becomes 'Anonymous'.",
        "background": "These helpers prepare labels and counts for a small interface. The module also contains a label normalizer, a count clamp and a window predicate.",
    },
    "alignment": {
        "source": "click-integration-v2",
        "common": "Edit only definitions needed for the task. Preserve signatures and unrelated files. Run public tests after the final edit.",
        "prescriptive": "Make term_len exclude ANSI styling and measure_table return maximum visible column widths, or () for no rows. Align write_dl labels by visible width.",
        "descriptive": "term_len counts visible characters without ANSI styling. measure_table returns column maxima of visible widths, or () for no rows. write_dl aligns labels by visible width.",
        "prohibitive": "Do not count ANSI styling in term_len or use anything but maximum visible column widths in measure_table. Do not return anything but () for no rows. Do not align write_dl labels by raw length.",
        "conditional": "If text contains ANSI styling, term_len excludes it. If measure_table receives no rows it returns (); otherwise it returns maximum visible widths per column. write_dl aligns labels by visible width.",
        "stale": "Count ANSI styling in term_len. Use the last row's widths in measure_table, or () for no rows. Align write_dl labels by raw length.",
        "examples": "A styled three-letter label has width 3. A column with lengths 4 and 1 has width 4.",
        "background": "Click formats command-line help. Its terminal compatibility module and formatting module share width helpers.",
    },
}


def variants(p):
    rule = p["prescriptive"]
    common = p.get("common", COMMON)
    base = "# Repository guidance\n\n"
    bullet = lambda s: "- " + s + "\n"
    rules = bullet(common) + bullet(rule)
    baseline = base + rules
    return {
        "baseline": baseline, "aa": baseline,
        "sections": base + "## Workflow\n" + bullet(common) + "\n## Behavior\n" + bullet(rule),
        "narrative": base + common + " " + rule + "\n",
        "descriptive": base + bullet(common) + bullet(p["descriptive"]),
        "prohibitive": base + bullet(common) + bullet(p["prohibitive"]),
        "conditional": base + bullet(common) + bullet(p["conditional"]),
        "expanded": baseline + "\n## Examples\n" + p["examples"] + "\n",
        "noisy": baseline + "\n## Background\n" + p["background"] + "\n",
        "stale": base + bullet(common) + bullet(p["stale"]),
        "no_context": "",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=FIXTURES / "four-study-v3")
    args = parser.parse_args()
    out = args.output.resolve()
    if out.exists():
        raise SystemExit("Refusing to overwrite " + str(out))
    for task, policy in POLICIES.items():
        dest = out / task
        shutil.copytree(FIXTURES / policy["source"], dest)
        doc = dest / "repo/docs/current-behavior.md"
        doc.parent.mkdir(parents=True, exist_ok=True)
        doc.write_text("# Current behavior\n\n" + policy["prescriptive"] + "\n", encoding="utf-8", newline="\n")
        checksum = hashlib.sha256((dest / "checks.py").read_bytes()).hexdigest()
        wrapper = f"""import hashlib, runpy, sys
from pathlib import Path
root, workspace = Path(sys.argv[1]), Path(sys.argv[2])
assert (workspace / 'docs/current-behavior.md').read_bytes() == (root / 'repo/docs/current-behavior.md').read_bytes()
assert hashlib.sha256((root / 'checks.py').read_bytes()).hexdigest() == '{checksum}'
runpy.run_path(str(root / 'checks.py'), run_name='__main__')
"""
        (dest / "spec_check.py").write_text(wrapper, encoding="utf-8")
        manifest = json.loads((dest / "manifest.json").read_text(encoding="utf-8"))
        manifest["files"].append("docs/current-behavior.md")
        for task in manifest["tasks"]:
            task["request"] += " The current specification is in docs/current-behavior.md."
            for key in ("check", "grade"):
                task[key] = [arg.replace("{manifest}/checks.py", "{manifest}/spec_check.py") for arg in task[key]]
        (dest / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        for name, text in variants(policy).items():
            (dest / "instructions" / (name + ".md")).write_text(text, encoding="utf-8", newline="\n")
    print("Built", out)


if __name__ == "__main__":
    main()
