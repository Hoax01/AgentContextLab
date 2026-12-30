# Four context experiments

## Design

The task, source snapshot, current specification and acceptance checks stay fixed within each task. The current specification is in `docs/current-behavior.md`. Both engines receive it. The Qwen wrapper supplies it with the target function, and Codex can inspect it in its workspace.

The following comparisons share the prescriptive baseline and a byte-identical A/A control.

| Experiment | Conditions |
|---|---|
| Structure | Bullets, sections, narrative |
| Style | Prescriptive, descriptive, prohibitive, conditional target rule |
| Quantity and relevance | Baseline, relevant examples, lower-relevance background, no AGENTS guidance |
| Staleness | Current guidance and deliberately outdated guidance |

The shared workflow rule remains prescriptive in the style experiment. The target rule changes style. Human review is still needed to judge semantic equivalence. Examples and background also differ in length and information content, so their comparison cannot isolate token count alone.

The stale condition intentionally conflicts with the current specification. Its score measures handling of that conflict. It is excluded from claims about equivalent rewrites. The no-context condition removes `AGENTS.md` guidance while retaining the task and current specification.

## Tasks and engines

- Click column measurement and row padding use real source with seeded defects.
- ItsDangerous text encoding uses real source with a seeded defect.
- Click alignment requires coordinated changes across two files.
- Display-name formatting is a synthetic calibration task and is reported separately.

The same source and fixed acceptance checks are used for both engines. Qwen uses a constrained function editor, so the two-file task runs only with the Codex agent. The Codex agent uses a fresh ephemeral CLI session and separate Git repository per run. Its requested model is `gpt-6-luna`. The local Qwen GGUF is identified in `STUDY.md`.

A third condition runs Codex through the constrained editor as well. It uses the same source excerpt, specification, edit application and public checks as Qwen. Codex still uses its CLI wrapper and provider defaults, has no controlled seed, and reports usage including CLI overhead. Its token budget is an outer check, and generation settings cannot be matched exactly. Compare the two direct editors on their common tasks. The full agent is a separate system-level comparison.

The Qwen harness automatically runs public checks after edits. Its check behavior cannot be compared with an agent's decision to run tests. Codex test execution is inferred from CLI events and command output. The different interfaces and task coverage prevent a clean model-size comparison.

## Runs and interpretation

The main batch uses two repetitions per task and condition. Qwen uses matched seeds beginning at 7100. Codex does not expose a controlled seed in this runner. Condition order is shuffled within each task and repetition. Reports keep infrastructure failures separate from task failures.

The checks test the current behavior and preservation of unrelated source and the specification. A loss is a baseline pass paired with a variant failure for the same task and repetition. Repetitions on one task are correlated. Counts are exploratory, especially with only a few real tasks.

The composite score also requires the original public-test files to remain unchanged. An agent may reasonably add regression coverage, especially without `AGENTS.md` guidance. The separate offline functional audit measures the behavior without penalizing test-file changes. Report both measures and inspect edits before calling them unnecessary.

## Reproduce

The builders for Click, ItsDangerous, calibration and Click integration are described in `STUDY.md`. Once their fixtures exist, build this study and run it from the project root.

~~~powershell
Set-Location E:\AgentContextLab
$env:TEMP = 'E:\AgentContextLab\tmp'
$env:TMP = $env:TEMP
$python = 'E:\CaptionAuditSmoke\venv\Scripts\python.exe'
& $python -B examples\four_study\build.py
./run_four_study.ps1 -Engine qwen -StartLocalServer
./run_four_study.ps1 -Engine codex
./run_four_study.ps1 -Engine codex-direct -StartLocalServer
& $python -B examples\four_study\functional_audit.py --include-matched --output studies\four-functional.json
& $python -B examples\four_study\report.py --include-matched --require-complete --functional studies\four-functional.json --output studies\four-summary.md
~~~

The builder refuses to overwrite existing fixtures. A new output directory can be selected with `--output`, but the batch script expects the default v3 location. Codex requires an existing CLI login and consumes account usage. The local server option stops only the server it starts.

Raw traces and workspaces are under `studies/`. Review them before sharing. Earlier v1/v2 pilots are excluded from the v3 summary.
