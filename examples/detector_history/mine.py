"""Collect public AGENTS.md commit history for manual case selection."""
import argparse
import json
from pathlib import Path
import time
import urllib.error
import urllib.request

REPOS = ["openai/codex", "astral-sh/ruff", "pydantic/pydantic", "fastapi/fastapi",
         "django/django", "pytest-dev/pytest", "pallets/flask", "huggingface/transformers",
         "microsoft/vscode", "cli/cli", "modelcontextprotocol/python-sdk", "sveltejs/svelte"]


def fetch(url):
    request = urllib.request.Request(url, headers={"User-Agent": "AgentContextLab-research",
                                                   "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    summary = []
    for repo in REPOS:
        url = "https://api.github.com/repos/" + repo + "/commits?path=AGENTS.md&per_page=12"
        try:
            commits = fetch(url)
            entry = {"repo": repo, "commits": [{"sha": c["sha"], "date": c["commit"]["committer"]["date"],
                      "message": c["commit"]["message"].splitlines()[0], "url": c["html_url"]} for c in commits]}
        except (OSError, ValueError, KeyError) as exc:
            entry = {"repo": repo, "error": str(exc)}
            if isinstance(exc, urllib.error.HTTPError) and exc.code in (403, 429):
                summary.append(entry)
                break
        summary.append(entry)
        (args.output / "history.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
        time.sleep(0.2)
    print("Collected", len(summary), "repositories")


if __name__ == "__main__":
    main()
