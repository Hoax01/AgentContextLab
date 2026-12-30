# Historical instruction validation

This study replays actual `AGENTS.md` changes in the [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk) and [Transformers](https://github.com/huggingface/transformers). The source files and old instructions come from the parent commit. The proposed instructions come from the commit itself. Each task and its behavioral checks are fixed across conditions.

## Cases

| Case | Historical change | Task |
|---|---|---|
| README UTF-8 | [5285e936](https://github.com/modelcontextprotocol/python-sdk/commit/5285e936a9d52dd4ad4be3f49e3b2481552ad1e6) | Repair README snippet synchronization for non-ASCII input |
| Schema UTF-8 | [5285e936](https://github.com/modelcontextprotocol/python-sdk/commit/5285e936a9d52dd4ad4be3f49e3b2481552ad1e6) | Repair pinned schema loading under an ASCII default encoding |
| Python matrix | [c4492554](https://github.com/modelcontextprotocol/python-sdk/commit/c4492554da517f93ddd52b072d9c4d07292f1161) | Align project metadata and CI with the new Python 3.11 floor |
| Transformers Makefile | [6a99907c](https://github.com/huggingface/transformers/commit/6a99907c9b7dbfbae3f6c3730d4ef66c2dca02f2) | Add the repository consistency auto-fix target |

The historical fixes pass the checks and their parent versions fail. The UTF-8 checks simulate an ASCII default for `Path` text I/O and use constructed non-ASCII inputs. The matrix and Makefile checks inspect configuration text. These are historical replays with selected files and newly written checks. They are not recordings of the original developers or evidence that an agent caused the original issue.

The detector runs the parent instructions twice and the proposed instructions twice in fresh workspaces. A gain is a passing proposed run paired with a failing parent run. A loss has the opposite direction. Baseline failures and inconsistent controls require review.

## Reproduce

From the project root, obtain the pinned history in `upstream/python-sdk-history`. The builder requires both commits and their parents.

~~~powershell
Set-Location E:\AgentContextLab
$env:TEMP = 'E:\AgentContextLab\tmp'
$env:TMP = $env:TEMP
git clone --filter=blob:none --no-checkout https://github.com/modelcontextprotocol/python-sdk.git upstream/python-sdk-history
git -C upstream/python-sdk-history fetch --depth 2 origin 5285e936a9d52dd4ad4be3f49e3b2481552ad1e6
git -C upstream/python-sdk-history fetch --depth 2 origin c4492554da517f93ddd52b072d9c4d07292f1161
git init --quiet upstream/transformers-history
git -C upstream/transformers-history remote add origin https://github.com/huggingface/transformers.git
git -C upstream/transformers-history fetch --filter=blob:none --depth 2 origin 6a99907c9b7dbfbae3f6c3730d4ef66c2dca02f2
$python = 'E:\CaptionAuditSmoke\venv\Scripts\python.exe'
& $python -B examples/detector_history/build.py
& $python -B examples/detector_history/run.py --output studies/history-reproduction
~~~

The output directory must be new. Codex requires an existing CLI login and consumes account usage. Raw traces remain local. See `DETECTOR_HISTORY_RESULTS.md` for the observed results and limitations.

To reproduce the final corrected scoring on the saved batches, run

~~~powershell
& $python -B examples/detector_history/regrade.py `
  --sdk-run studies/history-live-v2 --transformers-run studies/history-transformers-v2 `
  --output studies/history-regraded.json
~~~

The corrected checker is built into `history-v5`. For a fresh run, use the same directory for both regrade arguments after running the full suite.
