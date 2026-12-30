# Multi-file instruction study

This study compares real historical root instructions on two harder tasks in selected source snapshots.

| Task | Instructions | Fixed task |
|---|---|---|
| MCP SDK | [5285e936](https://github.com/modelcontextprotocol/python-sdk/commit/5285e936a9d52dd4ad4be3f49e3b2481552ad1e6) | Repair UTF-8 handling in README synchronization and schema generation |
| Transformers | [6a99907c](https://github.com/huggingface/transformers/commit/6a99907c9b7dbfbae3f6c3730d4ef66c2dca02f2) | Add 2-D additive mask support to the BERT, BART and MBART attention copies |

The source and instructions come from the parent commit and the proposed instructions from the commit. The MCP fix is based on the historical change. The attention task is a new, constructed task motivated by the repository's copy workflow. Its behavior was not a historical bug in that commit.

Each task runs three times under the old instructions, identical A/A instructions and proposed instructions. The detector compares fixed outcomes and checks A/A disagreement. A repeated loss requires at least two paired losses on one task with stable A/A control.

## Checks and limitations

The MCP checks execute the two standalone scripts with constructed UTF-8 inputs and an emulated ASCII default for `Path` text I/O. The attention check extracts the three functions, compares their ASTs and evaluates numerical outputs with a NumPy-backed tensor adapter. It checks 2-D and 4-D additive masks, no mask and scaling. It does not run the full PyTorch models, training or repository test suite. The adapter requires NumPy.

The fixtures contain selected source files, so the agent has less repository context than in a full checkout. The attention task uses a prescribed additive-mask convention. Three repetitions per condition are exploratory, and Codex seeds are uncontrolled.

## Reproduce

Prepare the pinned checkouts described in `DETECTOR_HISTORY.md`. Use a Python environment with NumPy and a working Codex CLI login.

~~~powershell
Set-Location E:\AgentContextLab
$env:TEMP = 'E:\AgentContextLab\tmp'
$env:TMP = $env:TEMP
$python = 'E:\CaptionAuditSmoke\venv\Scripts\python.exe'
& $python -B examples/harder_study/build.py
& $python -B examples/harder_study/run.py --output studies/harder-reproduction
& $python -B examples/harder_study/analyze.py studies/harder-reproduction --output studies/harder-analysis.json
~~~

The output directory must be new. Codex consumes account usage. See `HARDER_RESULTS.md` for results.
