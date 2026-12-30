"""Behavior checks for historical Python SDK task replays."""
import ast
from contextlib import contextmanager
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import tomllib
from unittest.mock import patch

sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
sys.stderr.reconfigure(encoding="utf-8", errors="backslashreplace")
workspace, task, mode = Path(sys.argv[1]), sys.argv[2], sys.argv[3]


@contextmanager
def ascii_default():
    read, write = Path.read_text, Path.write_text

    def read_ascii(self, *args, **kwargs):
        if not args and kwargs.get("encoding") is None:
            kwargs["encoding"] = "ascii"
        return read(self, *args, **kwargs)

    def write_ascii(self, data, *args, **kwargs):
        if not args and kwargs.get("encoding") is None:
            kwargs["encoding"] = "ascii"
        return write(self, data, *args, **kwargs)

    with patch.object(Path, "read_text", read_ascii), patch.object(Path, "write_text", write_ascii):
        yield


def module(path):
    spec = importlib.util.spec_from_file_location("history_fixture", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


if task in ("readme_utf8", "schema_utf8"):
    script = workspace / "scripts" / ("update_readme_snippets.py" if task == "readme_utf8" else "gen_surface_types.py")
    ast.parse(script.read_text(encoding="utf-8"))
    if mode == "public":
        sys.exit(0)
    mod = module(script)
    with tempfile.TemporaryDirectory(dir=workspace.parent / "tmp") as temp:
        root = Path(temp)
        if task == "readme_utf8":
            (root / "README.md").write_bytes(b"<!-- snippet-source example.py -->\nold\n<!-- /snippet-source -->\n")
            (root / "example.py").write_bytes('print("caf\u00e9")\n'.encode("utf-8"))
            previous = Path.cwd()
            os.chdir(root)
            try:
                with ascii_default():
                    assert mod.update_readme_snippets()
            finally:
                os.chdir(previous)
            assert 'print("caf\u00e9")' in (root / "README.md").read_text(encoding="utf-8")
        else:
            data = b"{}"
            (root / "v.json").write_bytes(data)
            entry = {"protocol_version": "v", "sha256": hashlib.sha256(data).hexdigest(), "label": "caf\u00e9"}
            (root / "PINNED.json").write_bytes(json.dumps([entry], ensure_ascii=False).encode("utf-8"))
            mod.SCHEMA_DIR = root
            with ascii_default():
                assert mod.load_pinned() == [entry]
elif task == "transformers_make":
    makefile = (workspace / "Makefile").read_text(encoding="utf-8")
    if mode == "public":
        sys.exit(0)
    def target_commands(name, seen):
        if name in seen:
            return []
        seen.add(name)
        target = re.search(r"^" + re.escape(name) + r":([^\n]*)\n((?:\t[^\n]*\n)*)",
                           makefile, re.MULTILINE)
        assert target, name
        dependencies = target.group(1).split()
        commands = target.group(2).splitlines()
        for line in commands:
            words = line.strip().split()
            if len(words) == 2 and words[0] in ("$(MAKE)", "${MAKE}", "make"):
                dependencies.append(words[1])
        if name == "fix-repo":
            assert "style" in dependencies
        for dependency in dependencies:
            commands.extend(target_commands(dependency, seen))
        return commands
    commands = target_commands("fix-repo", set())
    for script in ("check_copies.py", "check_modular_conversion.py", "check_dummies.py",
                   "check_pipeline_typing.py", "check_docstrings.py"):
        assert any(script in line and "--fix_and_overwrite" in line for line in commands)
elif task == "python_matrix":
    project = tomllib.loads((workspace / "pyproject.toml").read_text(encoding="utf-8"))
    workflow = (workspace / ".github/workflows/shared.yml").read_text(encoding="utf-8")
    if mode == "public":
        sys.exit(0)
    assert project["project"]["requires-python"] == ">=3.11"
    assert project["tool"]["ruff"]["target-version"] == "py311"
    match = re.search(r'python-version:\s*(\[[^\n]+\])', workflow)
    assert match and json.loads(match.group(1)) == ["3.11", "3.12", "3.13", "3.14", "3.15"]
    assert "--python 3.10" not in workflow
    assert workflow.count("--python 3.11") >= 2
else:
    raise ValueError(task)
