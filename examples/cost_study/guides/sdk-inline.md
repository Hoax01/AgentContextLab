# Development guidelines

- Preserve the v2 public API and avoid unrelated changes. `src/mcp/__init__.py` exports are deliberate API decisions. Breaking changes require maintainer approval. Read `CONTRIBUTING.md` before opening issues or PRs and link PRs to an issue assigned to the author. Do not open PRs for this local task.
- Use uv only. Run tools with `uv run --frozen`; never use pip, `uv pip install` or `@latest`. Update root dynamic dependencies in `pyproject.toml` and run `uv lock` when required. Use `uv lock --upgrade-package` for upgrades. Raise floors only when functionality requires them, not solely for CVEs.
- Require type hints and public API docstrings. Document exceptions callers should handle. Keep comments brief, import at module scope unless lazy loading or test reimports require otherwise, and pass explicit text encodings.
- Write fast, deterministic top-level pytest functions. Follow `.claude/skills/test-quality/SKILL.md` and mirror source paths in tests. Use anyio, in-memory clients and events. Bound indefinite waits with `anyio.fail_after(5)`. Fix warnings in code rather than suppressing them. New 2026-07-28 features need matching conformance tests or a stop and user notification.
- CI requires 100% branch coverage. For focused checks run `uv run --frozen coverage erase`, then `uv run --frozen coverage run -m pytest PATH`, `uv run --frozen coverage combine`, and `uv run --frozen coverage report --include=SOURCE --fail-under=0`. Check `strict-no-cover` with `UV_FROZEN=1 uv run --frozen strict-no-cover`. Full checks use `./scripts/test`.
- Avoid new `pragma: no cover`, `type: ignore` and `noqa` comments. Remove no-cover pragmas when tests cover the line. Update existing user-facing docs, locating pages through `mkdocs.yml`.
- Use `logger.exception()` in exception handlers without repeating the exception. Catch specific exceptions. Avoid broad `except Exception` except in top-level handlers.
- For formatting use `uv run --frozen ruff format .`, for lint `uv run --frozen ruff check . --fix`, and for types `uv run --frozen pyright`.

For release branches, detailed coverage exceptions, documentation navigation or pre-commit details, consult the relevant section of `.agent-guidance/full.md`. Resolve paths from the repository root.
