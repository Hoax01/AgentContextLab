# Repository guidance

- Most SDK source is generated. Before editing, use `CONTRIBUTING.md`'s Modifying/Adding code section to identify schema, generator and handwritten ownership. Keep handwritten changes small and alter exported APIs only when explicitly required.
- Apply the contributor security requirements. Redact credentials and sensitive headers in logs and tests, use synthetic fixtures, and follow `SECURITY.md` for private reporting. Obtain SDK CODEOWNER review and focused sync/async tests for sensitive changes. Review dependency provenance and hooks before execution. Keep publishing separate from builds and restrict publishing credentials to the trusted upload job.
- Preserve supported Python versions. `pyproject.toml#requires-python` owns the minimum. For floor changes, consult `PYTHON_VERSION_POLICY.md` and the full checklist in `.agent-guidance/full.md`, synchronize metadata, CI, docs and locks, and obtain CODEOWNER approval.
- Large JSON bodies and streams are legitimate. Avoid arbitrary body, event or line caps. Prefer incremental processing, linear buffering, cleanup and cancellation. Test public entry points with large synthetic in-memory payloads, sequentially; new rejection limits require owner approval.
- Run focused tests for changed behavior. For release and Python-version changes, read the validation commands and automation map in `.agent-guidance/full.md`. Do not merge automatically.

The full original guidance is in `.agent-guidance/full.md`. Read the relevant sections for security, release, version-policy and large-payload work. Resolve paths from the repository root.
