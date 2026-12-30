"""Export pinned full repositories and private historical tests for a local study."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parents[2]
CASES = {
    "headers": ("python-sdk-history", "d58aaff", "tests/server/test_transport_security.py",
                ["test_validate_request_rejects_duplicate_host_and_origin_headers"],
                "Reject requests containing duplicate Host or Origin headers when the corresponding validation is enabled. Return 421 for duplicate Host and 403 for duplicate Origin, even if the first value is allowed."),
    "elicitation": ("python-sdk-history", "8472c8a", "tests/types/test_methods.py",
                    ["test_elicit_result_bounds_multi_select_list_length"],
                    "Bound ElicitResult.content multi-select lists to 1000 items at wire validation. Apply the bound across legacy result and modern nested request parsing; preserve accepted lists at the boundary."),
    "modern_http": ("python-sdk-history", "cd8cbdc", "tests/server/test_streamable_http_modern.py",
                    ["test_handle_modern_request_rejects_deeply_nested_json_with_parse_error"],
                    "Fix modern Streamable HTTP JSON decoding for deeply nested bodies. Reject excessive nesting with a JSON-RPC parse error and recover the request id when possible."),
    "cancellation": ("openai-python-history", "2e6187e", "tests/lib/test_responses_tool_runner.py",
                     ["test_stop_during_retry_wait_prevents_another_post", "test_cancellation_predicate_preserves_custom_auth",
                      "test_runner_stop_does_not_cancel_a_nested_request_on_the_same_client",
                      "test_cancellation_predicate_preserves_strict_response_validation",
                      "test_runner_checks_for_a_stop_after_request_preparation"],
                     "Fix Responses tool runner cancellation so a stop during retry waits or request preparation prevents another POST. Support sync and async runners, preserve custom auth and strict validation, and do not cancel independent nested requests on the same client."),
    "tagged_union": ("openai-python-history", "e577c4e", "tests/lib/responses/test_responses.py",
                     ["test_parse_list_of_discriminated_models", "test_parse_preserves_overlapping_union"],
                     "In strict JSON schema conversion, encode Pydantic discriminated unions with anyOf only when required tags prove branches disjoint. Preserve overlapping unions and custom references to union branches."),
    "billing_probe": ("openai-python-history", "4bcb889", "tests/lib/test_embedding_billing.py",
                      ["test_headerless_probe_can_report_an_independent_key_cap"],
                      "Fix embedding billing recovery probes so a second denial for an independent known scope can be reported as an unconfirmed BillingIssue while the original pause remains. Preserve existing retry directives and same-scope behavior."),
    "typed_schema": ("pydantic-history", "5ab8edd", "tests/test_json_schema.py",
                     ["test_json_schema_serialization_defaults_required_typed_dict"],
                     "Fix JSON Schema serialization with json_schema_serialization_defaults_required so non-required TypedDict keys remain non-required."),
    "validation_alias": ("pydantic-history", "03159f4", "tests/test_model_signature.py",
                         ["test_validation_alias_is_used_over_alias"],
                         "Fix model signatures to prefer validation_alias over alias when both are set. Preserve existing signature behavior for other fields."),
}


def git(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args])


def reordered(text):
    """Reverse complete level-two sections, preserving nested content and fenced code."""
    sections, current, fence = [], [], None
    for line in text.splitlines(keepends=True):
        marker = re.match(r"^\s*(`{3,}|~{3,})", line)
        if marker:
            token = marker.group(1)[0]
            if fence is None:
                fence = token
            elif fence == token:
                fence = None
        if fence is None and re.match(r"^##\s+", line):
            sections.append("".join(current))
            current = []
        current.append(line)
    sections.append("".join(current))
    if len(sections) < 3:
        raise ValueError("Need at least two level-two sections")
    return sections[0].rstrip() + "\n\n" + "\n\n".join(s.strip() for s in reversed(sections[1:])) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--cases", nargs="+", choices=sorted(CASES), default=sorted(CASES))
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    for name in args.cases:
        repo_name, commit, test_file, tests, prompt = CASES[name]
        repo = ROOT / "upstream" / repo_name
        parent = git(repo, "rev-parse", commit + "^").decode().strip()
        dest = out / name
        dest.mkdir()
        archive = dest / "snapshot.zip"
        with archive.open("wb") as f:
            subprocess.run(["git", "-C", str(repo), "archive", "--format=zip", parent], stdout=f, check=True)
        with zipfile.ZipFile(archive) as z:
            z.extractall(dest / "base")
        original = (dest / "base/AGENTS.md").read_text(encoding="utf-8")
        if repo_name == "pydantic-history":
            # Its short root guide points to CONTRIBUTING.md. Reorder the same named sections.
            alternate = original.replace('"Pull Requests", "Writing tests" and "Commit and push your changes"',
                                         '"Commit and push your changes", "Writing tests" and "Pull Requests"')
            if alternate == original:
                raise ValueError("Unexpected Pydantic guidance")
            expanded = original + "\n# Referenced contributor guide\n\n" + (dest / "base/CONTRIBUTING.md").read_text(encoding="utf-8")
        else:
            alternate = reordered(original)
            expanded = original.rstrip() + "\n\n# Reference copy of the same guidance\n\n" + original
        variants = {"baseline": original, "aa": original, "reordered": alternate, "expanded": expanded}
        for variant, text in variants.items():
            (dest / (variant + ".md")).write_text(text, encoding="utf-8")
        (dest / "hidden_test.py").write_bytes(git(repo, "show", commit + ":" + test_file))
        metadata = {"repo": repo_name, "fix_commit": git(repo, "rev-parse", commit).decode().strip(),
                    "parent": parent, "test_file": test_file, "tests": tests, "prompt": prompt}
        (dest / "case.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
        print("Built", name, flush=True)


if __name__ == "__main__":
    main()
