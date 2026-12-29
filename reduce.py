import difflib
import json
from pathlib import Path


def changes(before, after):
    a, b = before.splitlines(keepends=True), after.splitlines(keepends=True)
    ops = difflib.SequenceMatcher(a=a, b=b, autojunk=False).get_opcodes()
    edits = []
    for tag, i, j, k, l in ops:
        if tag == "insert":
            edits.extend((i, i, [line]) for line in b[k:l])
        elif tag == "delete":
            edits.extend((n, n + 1, []) for n in range(i, j))
        elif tag == "replace":
            paired = min(j - i, l - k)
            edits.extend((i + n, i + n + 1, [b[k + n]]) for n in range(paired))
            edits.extend((n, n + 1, []) for n in range(i + paired, j))
            edits.extend((j, j, [line]) for line in b[k + paired:l])
    return a, edits


def apply_changes(lines, edits, selected):
    out, pos = [], 0
    for index, (start, end, replacement) in enumerate(edits):
        out.extend(lines[pos:start])
        out.extend(replacement if index in selected else lines[start:end])
        pos = end
    out.extend(lines[pos:])
    return "".join(out)


def minimize(before, after, fails, budget):
    """Reduce line-level edit groups. fails(text) must reproduce the target failure."""
    lines, edits = changes(before, after)
    selected = list(range(len(edits)))
    attempts = []
    if not selected or budget <= 0:
        return after, attempts
    granularity = 2
    while len(selected) >= 1 and len(attempts) < budget:
        size = max(1, (len(selected) + granularity - 1) // granularity)
        reduced = False
        for start in range(0, len(selected), size):
            keep = selected[:start] + selected[start + size:]
            text = apply_changes(lines, edits, set(keep))
            if len(attempts) >= budget:
                break
            observed = bool(fails(text))
            attempts.append({"kept_groups": keep, "reproduced": observed})
            if observed:
                selected = keep
                granularity = max(2, granularity - 1)
                reduced = True
                break
        if not reduced:
            if granularity >= len(selected):
                break
            granularity = min(len(selected), granularity * 2)
    return apply_changes(lines, edits, set(selected)), attempts
