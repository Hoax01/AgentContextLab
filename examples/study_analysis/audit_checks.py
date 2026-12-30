"""Conservatively infer public-suite checks after edits from Codex CLI events."""
import re

EDIT = re.compile(r"\b(?:write_bytes|write_text|writeFile|WriteAllText|WriteAllBytes|apply_patch|Set-Content|Out-File)\b|"
                  r"\bopen\([^\n]*?[, ]\s*['\"](?:w|a)[b+]?['\"]", re.I)
SUITE = re.compile(r"\b(?:unittest|pytest)\b", re.I)
UNIT_OK = re.compile(r"Ran\s+\d+\s+tests?\s+in[^\n]*\n(?:\s*\n)*OK(?:\s|$)")
PYTEST_OK = re.compile(r"\b\d+\s+passed\b")


def audit(events):
    last_edit = last_check = None
    for index, event in enumerate(events):
        if event.get("type") != "item.completed":
            continue
        item = event.get("item", {})
        if item.get("type") == "file_change":
            last_edit = index
        elif item.get("type") == "command_execution":
            command = item.get("command") or ""
            output = item.get("aggregated_output") or ""
            edit = EDIT.search(command)
            if edit:
                last_edit = index
            if (SUITE.search(command) and item.get("exit_code") == 0
                    and (UNIT_OK.search(output) or PYTEST_OK.search(output))):
                if not edit or edit.start() < SUITE.search(command).start():
                    last_check = index
    if last_edit is None:
        return {"observed": None, "reason": "No recognizable edit event"}
    return {"observed": last_check is not None and last_check >= last_edit,
            "last_edit_event": last_edit, "last_successful_suite_event": last_check}
