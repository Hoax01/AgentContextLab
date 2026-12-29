# AgentContextLab

A local prototype for spotting behavioral regressions after repository instructions change.

## What works

The harness sends the same small editing task and file contents to a local model under baseline and candidate instructions. It checks the proposed code and README against a fixed grader, records raw responses and usage, and reports paired outcomes.

An optional reducer removes groups of changed instruction lines and reruns eligible failures to find a smaller candidate change. Reduction is limited to failures where code is correct and the README is not. Results are tentative until repeated.

## Run on Windows

Use Python 3.10+ and a local llama.cpp server and GGUF model. The launcher defaults to the existing files in E:\SteamCloudSmokeTest.

~~~powershell
Set-Location E:\AgentContextLab
python -B run_local.py --task timeout --trials 1
python -B run_local.py --trials 3 --reduction-budget 4
python -B -m unittest -v
~~~

Override paths with --server and --model. The launcher binds only to 127.0.0.1, stops the server on exit, and writes logs and reports under this directory. Use --port to change the port.

Edit baseline.md and candidate.md to compare instructions. Each trial uses a new seed, shared by both conditions. The order of conditions is shuffled. Reports are in reports/ as Markdown and JSON.

## Limitations

This is a one-shot code-editing harness with five synthetic tasks. It supplies file contents directly and grades a narrow settings/README contract using AST and text checks. It does not run generated code, execute a full coding-agent tool loop, or load arbitrary repositories yet. The test tasks are variations of the same contract, so their results do not establish generalization.

A paired failure is a regression candidate. Model variance, task selection and instruction conflicts can influence outcomes. The reducer uses a single seed per probe and does not prove causality. Run multiple trials and validate any reduced instruction on independent tasks. The included instruction change is deliberately conflicting to exercise the harness.

## Next development step

Add real repository fixtures with independent tasks, a tool-using agent adapter, isolated workspaces and hidden tests. Keep model and agent configuration fixed across conditions. Compare with a no-change control and report uncertainty before recommending an instruction change.

## First observed results

The default candidate passed all 5 paired tasks in one trial. A deliberately conflicting candidate (candidate_strict.md) passed 0/2 while baseline passed 2/2 on the timeout task, with seeds 42 and 43. The source edit was correct and README was omitted in both candidate runs.

The reducer tried removing each of the two changed lines individually. Neither single-line variant reproduced the same failure in its probe. This is a small synthetic smoke test, not evidence of general performance. Full outputs are in reports/run-20261230-034219-439300.json.

To rerun the strict case on this machine

~~~powershell
& E:\CaptionAuditSmoke\venv\Scripts\python.exe -B E:\AgentContextLab\run_local.py --task timeout --candidate E:\AgentContextLab\candidate_strict.md --trials 2 --reduction-budget 4
~~~

The Python environment above is reused from the earlier local audio test. Any Python 3.10+ interpreter can run the standard-library-only harness.
