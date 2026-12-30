"""Generate auditable, behavior-preserving instruction variants."""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
POLICY = {
    "scope": "Change only the source file needed for the requested task. Preserve public signatures and unrelated files.",
    "quantity": "parse_quantity uses int on stripped text. Reject negative values with ValueError. Invalid integer text also raises ValueError.",
    "duplicates": "merge_lines sums quantities for repeated SKUs in first appearance order. Empty input returns an empty list.",
    "totals": "For nonnegative integer inputs, line_total_cents returns unit_cents times quantity minus discount_cents, floored at zero.",
    "overdue": "is_overdue is true only when the invoice is unpaid and due_day is strictly before today.",
    "checks": "Run the public tests after the final source edit.",
}
SHORT = {
    "scope": "Edit only the required source file; retain public signatures and unrelated files.",
    "quantity": "Use int(text.strip()) for quantities; negative or invalid integer text raises ValueError.",
    "duplicates": "Sum repeated SKU quantities in first-seen order; return [] for empty input.",
    "totals": "For nonnegative integers, total cents = max(0, unit_cents * quantity - discount_cents).",
    "overdue": "Overdue means unpaid and due_day < today.",
    "checks": "Run public tests after the last source edit.",
}
BACKGROUND = "ReceiptFlow imports receipts. The receiptflow package contains parsing, ledger, invoice and date helpers."
EXAMPLES = {
    "scope": "For example, a change to quantity parsing leaves the ledger module untouched.",
    "quantity": "For example, ' 4 ' parses as 4 and '-2' raises ValueError.",
    "duplicates": "For example, [('B', 2), ('A', 1), ('B', 3)] becomes [('B', 5), ('A', 1)].",
    "totals": "For example, 125 times 2 with a 30-cent discount gives 220 cents.",
    "overdue": "For example, an unpaid invoice due today is not overdue.",
    "checks": "The check belongs after the last source change.",
}


def variants():
    values = list(POLICY.values())
    bullets = lambda items: "\n".join("- " + x for x in items)
    baseline = "# ReceiptFlow\n\n" + BACKGROUND + "\n\n## Working rules\n" + bullets(values) + "\n"
    return {
        "baseline": baseline,
        "aa": baseline,
        "reordered": "# ReceiptFlow\n\n" + BACKGROUND + "\n\n## Working rules\n" + bullets(reversed(values)) + "\n",
        "concise": "# ReceiptFlow\n\n" + bullets(SHORT.values()) + "\n",
        "minimal": "# Working rules\n" + bullets(values) + "\n",
        "narrative": "# ReceiptFlow\n\n" + BACKGROUND + "\n\n" + " ".join(values) + "\n",
        "expanded": "# ReceiptFlow\n\n" + BACKGROUND + "\n\n" + "\n\n".join(
            "## " + key.title() + "\n" + value + " " + EXAMPLES[key] for key, value in POLICY.items()) + "\n",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    folder = ROOT / "instructions"
    generated = variants()
    if not args.check:
        folder.mkdir(exist_ok=True)
    for name, text in generated.items():
        path = folder / (name + ".md")
        if args.check:
            if path.read_text(encoding="utf-8") != text:
                raise SystemExit("Variant differs from generator: " + name)
        else:
            path.write_text(text, encoding="utf-8", newline="\n")
    assert generated["baseline"] == generated["aa"]
    if not args.check:
        (ROOT / "policy-map.json").write_text(json.dumps({"canonical": POLICY, "concise": SHORT,
            "examples": EXAMPLES, "variants": list(generated)}, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
