# Full-repository instruction study

This study compares Codex on historical bug fixes in complete Git snapshots of the MCP Python SDK, OpenAI Python SDK and Pydantic. Each task has three attempts under the original instructions, a byte-identical A/A control, reordered guidance and expanded guidance. For MCP and OpenAI, expansion duplicates the original guidance. Pydantic's short root guide references `CONTRIBUTING.md`, so its expansion includes that document and its reordering changes the order of the three named sections.

## Protocol

The source snapshot is the parent of the historical fix. The agent receives the task description, the full repository and the selected `AGENTS.md`. The historical regression tests are applied only after the agent finishes. Each run gets a fresh, history-free Git repository and an isolated Codex home with memories and user configuration disabled. The runner randomizes execution order with a fixed scheduling seed. Codex generation itself has no seed control here.

The grader runs selected tests from the historical fix with a separately prepared Python environment. Before running the study, `validate.py` checks that the parent fails and the historical source passes. The selected tests cover specific behavior and do not replace the full upstream suites. The historical instructions and tasks were selected from local checkouts. No changes are submitted upstream.

The section reversal preserves each section's contents. It can still change emphasis and may affect references to ordering. Expansion tests duplicated or transcluded guidance, which can change what the agent notices. These transformations need human review before claiming strict semantic equivalence. Pydantic's expansion also changes how much referenced guidance is immediately visible.

## Reproduce on Windows

Use Python 3.12, Git, a logged-in Codex CLI and `uv` 0.9.5 or compatible. The source repositories must be available in `upstream/python-sdk-history`, `upstream/openai-python-history` and `upstream/pydantic-history`, with the commits referenced in `examples/full_study/build.py`. The scripts execute generated code during grading. Use trusted repositories and an appropriately isolated environment. Codex sessions consume account usage.

```powershell
Set-Location E:\AgentContextLab
$env:TEMP = 'E:\AgentContextLab\tmp'
$env:TMP = $env:TEMP
$env:UV_CACHE_DIR = 'E:\AgentContextLab\tmp\uv-cache'
$python = 'E:\CaptionAuditSmoke\venv\Scripts\python.exe'
$uv = 'E:\AgentContextLab\tmp\tools\uv.exe'
& $python -B examples/full_study/build.py --output studies/full-reproduction
& $python -B examples/full_study/prepare_git.py studies/full-reproduction
$env:UV_PROJECT_ENVIRONMENT = 'E:\AgentContextLab\tmp\env-sdk'
& $uv sync --project studies/full-reproduction/headers/base --frozen --no-default-groups --no-install-workspace --python $python
& $uv pip install --python tmp/env-sdk/Scripts/python.exe pytest==9.2.0 pytest-asyncio==1.5.0 trio==0.35.0
$env:UV_PROJECT_ENVIRONMENT = 'E:\AgentContextLab\tmp\env-openai'
& $uv sync --project studies/full-reproduction/cancellation/base --frozen --no-default-groups --no-install-workspace --python $python
& $uv pip install --python tmp/env-openai/Scripts/python.exe pytest==9.2.0 pytest-asyncio==1.5.0 inline-snapshot==0.38.0
& $uv venv --python $python tmp/env-pydantic
& $uv pip install --python tmp/env-pydantic/Scripts/python.exe pydantic-core==2.50.0 annotated-types typing-extensions typing-inspection pytest==9.2.0 pytest-asyncio==1.5.0 dirty-equals hypothesis
& $python -B examples/full_study/validate.py studies/full-reproduction
& $python -B examples/full_study/run.py studies/full-reproduction --output studies/full-reproduction-runs --trials 3 --trust-repo
& $python -B examples/full_study/analyze.py studies/full-reproduction-runs --output studies/full-reproduction-score.json --markdown studies/full-reproduction-report.md
```

`--cases` selects tasks. `--resume` skips saved traces after a clean interruption. An incomplete directory without a trace requires inspection before retrying. The runner refuses to overwrite it. Use `audit.py` with the run directories and `--output` to inspect changed paths and approximate test-command counts. Raw workspaces and traces remain under `studies/`.

## Interpretation

Compare each variant against the original and the identical control. A single paired loss can reflect model randomness. Repeated losses with stable A/A controls warrant trace review. Small, correlated samples cannot establish a general effect. A task where every condition fails offers little information about instruction sensitivity. Report infrastructure failures separately.
