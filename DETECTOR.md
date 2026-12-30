# Repository instruction regression detector

The detector runs a trusted coding-task suite with the old instructions, an identical old-instructions control, and the proposed instructions. Each run gets a fresh workspace. It compares task outcomes across repetitions and saves the underlying reports and traces.

## Run a comparison

Use an existing trusted manifest such as the fixtures described in `STUDY.md`. The manifest lists copied files, task requests, public checks and fixed grading commands. For this runner each task also needs a target and symbol. The old and new files can be anywhere on the local filesystem.

~~~powershell
Set-Location E:\AgentContextLab
$env:TEMP = 'E:\AgentContextLab\tmp'
$env:TMP = $env:TEMP
$python = 'E:\CaptionAuditSmoke\venv\Scripts\python.exe'
& $python -B -m agentlab.detector compare `
  --manifest studies\fixtures\four-study-v3\rows\manifest.json `
  --old baseline.md --new candidate.md --engine codex --model gpt-6-luna `
  --windows-sandbox unelevated --trials 2 --output studies\my-comparison --trust-repo
~~~

The output directory must be new. Codex requires a CLI login and consumes account usage. The `qwen` engine uses the existing JSON-action agent and a running local llama.cpp endpoint. See `STUDY.md` for server setup. This engine differs from the constrained editor used in the four-experiment study.

Checks execute repository code with the current user's privileges. Use trusted fixtures and an appropriately isolated environment. The runner does not submit changes or open pull requests.

## Interpret the result

- `regression_signal` and exit 1 mean a task lost at least two paired repetitions with no observed A/A disagreement on that task.
- `no_regression_observed` and exit 0 mean all baseline runs passed and no loss or A/A disagreement was observed.
- `review` and exit 2 cover isolated losses, baseline failures or A/A disagreement.
- `inconclusive` and exit 2 cover incomplete or infrastructure-failed runs.

The threshold is a practical alert rule. It does not provide a statistical guarantee. Codex seeds are uncontrolled, repeated tasks are correlated, and results depend on the task suite and grader. Review the traces before attributing a loss to the instruction change. The original composite graders may penalize legitimate test additions.

An existing study can be analyzed without rerunning agents.

~~~powershell
& $python -B -m agentlab.detector analyze PATH_TO_REPORT_JSON `
  --new stale --output studies\review-existing
~~~

The report must contain a byte-identical A/A control and its recorded hash.

## Validation

The validation suite uses pinned Click, ItsDangerous, humanize, packaging and tabulate source. The first two fixtures are described in `STUDY.md`. Clone the last three into `upstream/humanize`, `upstream/packaging` and `upstream/tabulate` and check out the revisions in `examples/detector_validation/build.py`. The builder checks those revisions. It also supplies a generated version module for humanize.

~~~powershell
& $python -B examples\detector_validation\build.py
& $python -B examples\detector_validation\run.py --output studies\detector-validation
& $python -B examples\detector_validation\score.py studies\detector-validation
~~~

The validator runs equivalent rewrites, removed task rules and conflicting rules alongside shared baseline and A/A runs. The scoring script compares detector decisions with separately executed behavior-only checks. These references use the same paired decision rule and are not independent human judgments. The raw reports and workspaces remain local.

See `DETECTOR_RESULTS.md` for the completed batch and its limitations.
