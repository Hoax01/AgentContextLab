# AgentContextLab

Evaluate changes to repository instructions against coding tasks. The CLI compares the original `AGENTS.md`, an identical control, and a proposed version. It reports task outcomes, token usage and evidence for review.

## Quick start

Python 3.10+, Git and a logged-in Codex CLI are required for the Codex runner. From the repository root

```powershell
python -m agentlab --help
python -m agentlab inspect examples/stock_demo/baseline.md examples/stock_demo/candidate.md
python -m agentlab compare --manifest examples/stock_demo/manifest.json --old examples/stock_demo/baseline.md --new examples/stock_demo/candidate.md --engine codex --trials 2 --output results/stock-review --trust-repo
```

The example intentionally contains conflicting instructions to demonstrate review signals. Codex consumes account usage. Choose a fresh output directory for each comparison. On Windows, add `--windows-sandbox unelevated` if required by your Codex installation.

See the [sample tradeoff report](examples/stock_demo/sample-tradeoffs.md) from a two-trial Codex smoke run. The example deliberately conflicts with the grading policy, so its alert demonstrates the workflow and does not establish an unintended regression.

For an installed command, run `python -m pip install -e .` and use `agentlab` in place of `python -m agentlab`. The CLI has no runtime Python dependencies.

## Commands

| Command | Purpose |
|---|---|
| `inspect OLD [NEW]` | Show guide sizes and a text diff. Add `--json` for structured output. |
| `suggest OLD --output NEW` | Create a new file with exact repeated prose paragraphs removed within sections. Review the diff before testing. |
| `compare --help` | Run trusted tasks under original, A/A and candidate instructions. |
| `report REPORT_JSON` | Summarize a saved comparison and its token trade-offs. |

`compare` saves the detector report and, when available, `tradeoffs.md` and `tradeoffs.json` in the output directory. The underlying report and traces are under `runs/`. To estimate costs using your own prices per million uncached input, cached input and output tokens

```powershell
python -m agentlab report PATH_TO_REPORT_JSON --rates 2 1 4 --json
```

Those example rates are hypothetical. Missing usage stays unknown. Cached input is part of total input. The report compares per-run averages and includes failed task attempts in usage.

## Bring a repository

Create a manifest using [the bundled example](examples/stock_demo/manifest.json). `repo_root` and instruction paths are relative to the manifest directory. List the files to copy, writable paths, and tasks with a request plus `check` and `grade` argument arrays. Commands support `{python}`, `{manifest}` and `{workspace}`. The Codex runner can edit multiple copied files. The local Qwen runner requires a target path and function symbol for each task and a running llama.cpp endpoint.

Checks execute code with your privileges. Use trusted manifests and an appropriately isolated environment. The adapter copies listed files and is not itself an OS sandbox. Do not commit traces containing private code or credentials.

## Reading the verdict

- `regression_signal` exits 1 when a task repeatedly loses with a stable A/A control.
- `no_regression_observed` exits 0 when the observed comparisons have no losses or control disagreements.
- `review` and `inconclusive` exit 2 when results are noisy, baseline tasks fail, or evidence is incomplete.

These are practical review signals. Task quality, sampling variation and small samples limit attribution. A deliberate policy change may correctly cause a different result. Review the intended specification and traces before treating a loss as a regression.

## Evidence

The [full-repository study](FULL_RESULTS.md) found no consistent regression from equivalent rewrites. The [cost study](COST_RESULTS.md) found that aggressive shortening could increase session usage. The [held-out validation](COST_HELDOUT_RESULTS.md) found 10.8% lower input usage for one reviewed inline guide across 36 sessions, with 10/12 passes versus 11/12 original and 10/12 identical control. This does not establish quality equivalence or general savings.

The [research guide](RESEARCH_GUIDE.md) links the earlier experiments, protocols and limitations. Run the offline test suite with `python -B -m unittest discover -v`.
