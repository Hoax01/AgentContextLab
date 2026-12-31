# AgentContextLab

The latest full-repository Codex study is documented in [FULL_RESULTS.md](FULL_RESULTS.md). See [FULL_STUDY.md](FULL_STUDY.md) for the runner and reproduction steps.

The cost-reduction experiments are in [COST_RESULTS.md](COST_RESULTS.md) and [COST_STUDY.md](COST_STUDY.md).

AgentContextLab compares coding-agent behavior before and after a change to root `AGENTS.md`. It runs locally with a GGUF model through llama.cpp. The goal is to find reproducible behavioral regressions and preserve the evidence needed to investigate them.

The regression detector compares old and proposed instructions with an identical A/A control. See [DETECTOR.md](DETECTOR.md) for usage and [DETECTOR_RESULTS.md](DETECTOR_RESULTS.md) for validation results. The Codex option uses the configured CLI account.

## Fixed-policy study

The primary study compares rewrites of the same intended policy against fixed acceptance checks. See [RESULTS.md](RESULTS.md) for the findings and [STUDY.md](STUDY.md) for the variants, controls, real-repository fixtures, commands and limitations. Earlier `policy` experiments deliberately changed the policy while retaining baseline checks. Their failures do not establish that a rewrite caused a regression.

## Quick start

The Windows commands below use the existing Python, llama.cpp server and Qwen 1.5B model on this machine. Python 3.10 or newer is required. No Python packages or paid APIs are needed.

~~~powershell
Set-Location E:\AgentContextLab
$python = 'E:\CaptionAuditSmoke\venv\Scripts\python.exe'
& $python -B -m unittest discover -v
& $python -B run_agent_local.py --task remaining_days --trials 1
& $python -B run_agent_local.py --suite verification --trials 2
~~~

The launcher starts a loopback-only server, waits for health, runs the experiment and stops its own server on exit. Override `--server`, `--model` or `--port` when needed. Each run writes to `experiments/` and keeps a checkpoint after every trial condition.

For an already running server, use `python -B -m agentlab.experiment --url http://127.0.0.1:19003`. Use `--help` for all options. Repeated `--task` flags select tasks. `--baseline` and `--candidate` load your own instruction files. `--context-mode on-demand` makes the agent read files explicitly. The default preloads the fixture files.

`--instruction-mode tool` requires the agent to read root `AGENTS.md` through a tool before acting. The default `system` mode places the instructions in the system message. The extra read consumes a step in tool mode.

`--token-budget 12000` limits total reported prompt and completion tokens per run. The harness preflights each request using llama.cpp's chat template and tokenizer, reserves a small margin, and caps completion tokens. It stops if the remaining budget cannot fit another request. Backend token accounting may differ, so an observed overrun is recorded as a budget failure. The server must support the template and tokenize endpoints.

## How a comparison works

Each task and seed is run under baseline and candidate instructions in fresh workspaces. Condition order is shuffled. The local agent uses bounded JSON actions for reading, replacing, writing, checking and finishing. Hidden cases and the grader stay outside its accessible paths.

The `docs` suite checks behavior, unrelated functions and the matching documentation rule. The `verification` suite checks behavior, preservation and a successful public check after the final source edit. Its default instructions intentionally disagree about checking. A paired regression means baseline passed and candidate failed for the same task and seed.

The `policy` suite gives an underspecified task whose edge behavior is defined in `AGENTS.md`. The candidate changes those rules while the grader holds the baseline behavior fixed. A failure can therefore reflect an intentional policy change. Review the intended specification before calling it a regression.

Reports contain the instructions, configuration, model endpoint metadata, file hashes, individual grades and trace paths. New reports also fingerprint the harness. Inspect `report.md`, `report.json` and each run's `trace.json` and `workspace/`. A run marked `running` may be incomplete. Multiple seeds on the same small set of tasks are correlated.

Resume an interrupted bundled run with `python -B -m agentlab.experiment --resume PATH_TO_RUN_DIRECTORY`. Resume uses the saved configuration and requires the same harness fingerprint and model endpoint metadata. This metadata cannot verify the model file contents, so keep the same GGUF and server settings. `python -B -m agentlab.analyze PATH_TO_REPORT_JSON` summarizes grade components, model calls and reported token usage.

For an offline, expandable HTML view of a report, run `python -B report_view.py PATH_TO_REPORT_JSON`. It creates `view.html` next to the report.

The `evidence/` directory includes a reviewed example pair from the synthetic ReceiptKit fixture. Use `export_evidence.py` to prepare another pair for review. Inspect exports for sensitive information before sharing.

## Trusted repository adapter

For a local repository with trusted checks, create a manifest like `examples/stock_demo/manifest.json`. Its `repo_root` is relative to the manifest directory. List the files to copy, writable paths, baseline and candidate instruction files, and task-specific public and grading commands. Commands are argument arrays and support `{python}`, `{manifest}` and `{workspace}` substitutions. The grading command should exercise hidden cases and any required behavior checks.

~~~powershell
& $python -B run_agent_local.py --repo-manifest examples/stock_demo/manifest.json --trust-repo
~~~

The adapter executes configured commands against model-edited code. Use it only with trusted repositories and commands in an appropriately isolated environment. The `--trust-repo` flag acknowledges this execution. It is not an OS sandbox. The agent cannot issue arbitrary shell commands through its tools, but a configured test can execute code with the current user's privileges. The adapter copies only explicitly listed files.

For nested instructions, see `examples/stock_demo/manifest-scoped.json`. Its `scoped_instructions` maps each nested `AGENTS.md` path to baseline and candidate files. The adapter delivers applicable scoped instructions before the first access to a file in that directory. This adds a tool turn, which counts against the step budget.

The repository adapter also accepts `--context-mode preload` for small repositories. It supplies the listed files in the initial context. The default `on-demand` mode supplies file contents through tool actions.

## Reduction

`--reduction-budget 4` on the bundled experiment tries removing groups of changed instruction lines for eligible regressions. Each probe reruns the candidate and checks the original failure signature. This is tentative single-seed evidence.

For a completed regression, `python -B -m agentlab.repro REPORT_JSON --task TASK --trial 0 --budget 4` first confirms the original pair and then tries removing unrelated fixture functions. The budget counts additional paired probes. The server must remain available. Existing output directories are never overwritten.

For a trusted repository report, `python -B -m agentlab.reduce_repo REPORT_JSON MANIFEST --task TASK --trial 0 --budget 4 --trust-repo` confirms the pair and reduces the changed root instruction lines. Add `--scope src/AGENTS.md` to reduce a nested instruction file. The tool requires the original harness and model endpoint metadata. Generated code is executed by the configured checks.

Use `--confirmations 2` to require the original pair and each retained reduction to reproduce across two seeds. Additional seeds are offset by 1,000. This increases inference cost and still leaves held-out validation useful.

## Evidence and limitations

The initial full paired run in `experiments/20261230-035001-34d417c9` produced zero complete passes in either condition across eight pairs. Baseline had correct hidden behavior in 6/8 runs and candidate in 5/8. Both had 0/8 documentation passes. This exposes a limitation of that prompt and contract. It does not establish a regression caused by the candidate instructions.

The bundled evaluator accepts a narrow pure-function AST subset and runs in a timeout-limited child process. It is not a security sandbox. The fixtures are synthetic, the model is small, and the supplied instruction changes are deliberately conflicting. Validate findings on independent tasks, realistic instructions and the actual agent and model used in production. A single paired failure does not establish causality or novelty.

See `PROGRESS.md` for current experiments, `EXPERIMENTS.md` for the experiment ledger, `RELATED_WORK.md` for overlapping research and `LEGACY.md` for the earlier one-shot prototype.
