# Development guidelines

- Follow repository contribution and release rules. Read `CONTRIBUTING.md` before opening issues or PRs. Link PRs to an issue assigned to the author. Preserve the v2 public API and avoid unrelated changes.
- Use uv only. Run tools with `uv run --frozen`. Never use pip, `uv pip install` or `@latest`. For root runtime dependencies, update the dynamic dependency list in `pyproject.toml` and run `uv lock`. Raise dependency floors only for required functionality.
- Type all code, document public APIs and expected exceptions, keep comments brief, put imports at the top unless lazy loading is necessary, and pass explicit text encodings. Treat exports in `src/mcp/__init__.py` as public API decisions.
- Write deterministic, fast, top-level pytest functions using anyio. Follow `.claude/skills/test-quality/SKILL.md` and mirror the source test path. Prefer in-memory tests and events to sleeps. Bound indefinite waits with `anyio.fail_after(5)`. Fix warnings rather than suppressing them.
- Run focused tests with `uv run --frozen pytest`. Follow the coverage procedure in `.agent-guidance/full.md` for touched code. Avoid new `pragma: no cover`, `type: ignore` and `noqa` comments. Update existing docs for user-visible changes. New 2026-07-28 features need matching conformance tests or a stop and user notification.
- Use `logger.exception()` in exception handlers without repeating the exception. Catch specific exceptions. Avoid broad `except Exception` except at top-level handlers.

For detailed coverage, formatting, type checks, documentation navigation, release branches and exceptions, read `.agent-guidance/full.md`. Resolve paths in that guide from the repository root.
