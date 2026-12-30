"""Run Codex through the same constrained edit interface as local Qwen."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from examples.direct_study import run as direct

MODEL = os.environ.get("FOUR_CODEX_MODEL", "gpt-6-luna")
EXTRA = """Return only the requested Python code. Do not use tools, read files, or edit files.
The caller supplies all context and will apply and validate your response."""


def main():
    auth = Path.home() / ".codex/auth.json"
    if not auth.is_file():
        raise SystemExit("Codex file-based login is required")
    executable = shutil.which("codex")
    if not executable:
        raise SystemExit("Codex CLI is required")
    original_write = direct.write_json
    with tempfile.TemporaryDirectory(prefix="four-codex-", dir=ROOT / "tmp") as temp:
        home = Path(temp)
        shutil.copy2(auth, home / "auth.json")
        cwd = home / "empty"
        cwd.mkdir()
        env = os.environ.copy()
        env.update(CODEX_HOME=str(home), TEMP=str(home), TMP=str(home))
        subprocess.run(["git", "init", "--quiet"], cwd=cwd, check=True, capture_output=True)
        version = subprocess.check_output([executable, "--version"], text=True).strip()

        def generate(url, messages, seed, temperature, max_tokens):
            prompt = EXTRA + "\n\n" + "\n\n".join(m["role"].upper() + "\n" + m["content"] for m in messages)
            argv = [executable, "exec", "--ephemeral", "--ignore-user-config", "--no-read-memories",
                    "--no-subagents", "--web-search", "disabled", "--sandbox", "read-only",
                    "--model", MODEL, "--json", "-C", str(cwd), "-"]
            try:
                proc = subprocess.run(argv, input=prompt, text=True, capture_output=True, cwd=cwd, env=env,
                                      timeout=180, encoding="utf-8", errors="replace")
            except subprocess.TimeoutExpired as exc:
                raise ValueError("Codex turn timed out") from exc
            events = []
            for line in proc.stdout.splitlines():
                try:
                    events.append(json.loads(line))
                except ValueError:
                    pass
            items = [e.get("item", {}) for e in events if e.get("type") == "item.completed"]
            if proc.returncode or not any(e.get("type") == "turn.completed" for e in events):
                raise ValueError("Codex turn failed")
            if any(item.get("type") in ("command_execution", "file_change", "mcp_tool_call", "web_search")
                   for item in items):
                raise ValueError("Codex used a tool in the constrained interface")
            messages_out = [item.get("text", "") for item in items if item.get("type") == "agent_message"]
            usage = next((e.get("usage", {}) for e in reversed(events) if e.get("type") == "turn.completed"), {})
            if not messages_out:
                raise ValueError("Codex returned no code")
            return messages_out[-1], {"total_tokens": usage.get("input_tokens", 0) + usage.get("output_tokens", 0),
                                      "provider_usage": usage}

        def write(path, data):
            if path.name == "report.json":
                data["engine"] = "codex-direct"
                data["model"] = {"requested_model": MODEL, "cli_version": version, "seed_control": False}
                data["four_wrapper_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
            original_write(path, data)

        direct.generate = generate
        direct.write_json = write
        direct.excerpt = __import__("examples.four_study.qwen", fromlist=["excerpt_with_spec"]).excerpt_with_spec
        direct.main()


if __name__ == "__main__":
    main()
