"""Build four preselected held-out SDK cases for the fixed inline-guide study."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from examples.full_study.build import git

CASES = {
    "binary_resource": ("5b6653f4", "tests/server/mcpserver/resources/test_http_resources.py",
        ["test_binary_response_reaches_the_client_intact_as_a_blob",
         "test_textual_mime_type_is_served_as_text_despite_an_invalid_byte"],
        "Preserve binary HTTP resource responses as blobs without corrupting bytes. Keep textual responses as text."),
    "issuer": ("f41a5193", "tests/server/auth/test_routes.py",
        ["test_auth_settings_preserves_path_less_issuer", "test_build_metadata_serves_issuer_without_trailing_slash"],
        "Preserve path-less issuer and resource URLs in AuthSettings and serve the configured issuer exactly without a trailing slash. Keep generated endpoint URLs correct."),
    "tool_header": ("3d0c40d8", "tests/server/mcpserver/tools/test_base.py",
        ["test_tool_with_an_invalid_x_mcp_header_annotation_is_rejected_at_registration",
         "test_tool_with_valid_x_mcp_header_annotations_is_registered"],
        "Reject tools with invalid x-mcp-header annotations at registration with a useful InvalidSignature, while accepting valid annotations."),
    "tool_name": ("1216c536", "tests/shared/test_tool_name_validation.py",
        ["test_validate_tool_name_rejects_invalid_characters[with_trailing_newline]",
         "test_validate_tool_name_rejects_invalid_characters[max_length_with_trailing_newline]"],
        "Reject trailing newlines in tool-name and URI-template variable validation. Preserve valid names and templates."),
}

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", type=Path, required=True)
    out = p.parse_args().output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    repo = ROOT / "upstream/python-sdk-history"
    for name, (commit, test_file, tests, prompt) in CASES.items():
        parent = git(repo, "rev-parse", commit + "^").decode().strip()
        dest = out / name
        dest.mkdir()
        archive = dest / "snapshot.zip"
        with archive.open("wb") as f:
            subprocess.run(["git", "-C", str(repo), "archive", "--format=zip", parent], stdout=f, check=True)
        with zipfile.ZipFile(archive) as z:
            z.extractall(dest / "base")
        (dest / "baseline.md").write_text((dest / "base/AGENTS.md").read_text(encoding="utf-8"), encoding="utf-8")
        (dest / "hidden_test.py").write_bytes(git(repo, "show", commit + ":" + test_file))
        meta = dict(repo="python-sdk-history", fix_commit=git(repo, "rev-parse", commit).decode().strip(),
                    parent=parent, test_file=test_file, tests=tests, prompt=prompt)
        (dest / "case.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
        print("Built", name, flush=True)

if __name__ == "__main__":
    main()
