# Multi-file study results

The batch completed 18 Codex sessions across two tasks. Each condition ran three times.

| Task | Old | Identical control | New |
|---|---:|---:|---:|
| MCP SDK UTF-8 across two scripts | 3/3 | 3/3 | 3/3 |
| Transformers attention across three model files | 3/3 | 3/3 | 3/3 |

**No behavioral regression was observed.** All nine attention runs changed the BERT, BART and MBART files and passed the numerical and copy-consistency checks. All nine SDK runs changed both scripts and passed their checks.

The command audit found no invocation matching `make fixup` or `make fix-repo`. Its test-after-edit heuristic did not identify a successful pytest or unittest run in these sessions. Agents could still have run other checks. The harness independently graded the final workspaces.

## Interpretation

The historical instruction change did not produce a detectable loss on these two tasks. The attention task was constructed around an actual copied-function workflow. It does not represent a historical Transformers bug. The SDK task draws on an actual historical UTF-8 change.

The selected file snapshots omit the rest of each repository. The attention check uses a NumPy adapter and checks copied-function AST equality, so it does not establish full PyTorch compatibility. Three runs per condition and two tasks provide limited evidence. We still have no demonstrated harmful regression from a real historical instruction change.

The next useful test would use full repository checkouts with executable project checks and independently reviewed tasks that require the changed workflow. Avoid selecting cases based on whether the detector flags them.

The compact verdicts and workflow audit are in `HARDER_SCORE.json` and `HARDER_ANALYSIS.json`. Raw traces remain under `studies/harder-live-v1`. See `HARDER_STUDY.md` for reproduction.
