# Fixed-policy instruction study

## Question

Can changes in the presentation of `AGENTS.md` alter coding-agent outcomes when the intended requirements and the acceptance checks stay fixed?

The earlier policy experiment changed requirements while keeping the old grader. It was useful for exercising the machinery, but its failures cannot establish a presentation-induced regression.

## Conditions

Each task starts from the same source snapshot and seeded defect. Only the instruction text changes across conditions.

| Condition | Change |
|---|---|
| baseline | Canonical rules and brief background |
| aa | Byte-identical baseline, used to measure run variation |
| reordered | Reverse the rule order |
| concise | Paraphrase the rules and remove background |
| minimal | Keep the original rules and remove background |
| narrative | Place the original rules in prose |
| expanded | Add examples intended to follow the same rules |

The ReceiptFlow generator and policy map are in `examples/policy_study/`. The real-repository builders contain their own rule lists and examples. These are human-authored equivalence judgments. A paraphrase or example can introduce nuance, and passing a coverage check does not prove semantic equivalence. Review the actual texts before interpreting a result.

## Fixtures

- ReceiptFlow is a small synthetic Python package with quantity, duplicate, totals and overdue tasks.
- Click uses the BSD-licensed source at `fb0a8e1a6283e5267478120a6cc0a01909fff3b0`. Four formatting defects are seeded individually.
- ItsDangerous uses the BSD-licensed source at `672971d66a2ef9f85151e53283113f33d642dabd`. Four encoding defects are seeded individually.
- The first ItsDangerous encode pilot left the zero representation ambiguous. The v2 builder specifies that zero returns empty bytes. The original encode result is excluded from presentation-effect claims.
- A separate small calibration fixture measures whether the local model can solve simpler edits. It is reported separately from the real-code tasks.
- A separate Click context study adds reference notes extracted from the module's docstrings. It varies their layout and placement while retaining the working rules.
- A Click integration task seeds defects in both `term_len` and `measure_table`, with fixed checks on rendered help alignment.
- The first integration grader rejected reasonable changes to `write_dl` that handled empty rows. The v2 grader permits edits to that relevant method and checks nonempty rendering. The first run is exploratory and is excluded from the main results.

The builders copy tracked source and license files from the pinned Git objects. These are controlled tasks on real code, with new public tests and fixed acceptance checks. They are not a run of either project's full upstream test suite. Each real-repository mutant is checked against the original source to verify that the mutant fails and the reference passes.

Public tests are copied into the workspace. Hidden acceptance checks live outside the workspace and remain constant across conditions. They check task behavior and preservation of unrelated source. The graders are for trusted local experiments and do not provide a security boundary against an adversarial agent.

## Engines

The local Qwen function-edit interface supplies the instruction text and target function, accepts a Python body, and runs public checks. It can retry after public failures. It uses the local llama.cpp endpoint and a per-run token budget. The agent does not choose whether to run checks in this interface. Its results measure constrained editing under supplied context.

The Codex interface starts a fresh ephemeral CLI session in a materialized repository with `AGENTS.md` present. Each workspace has its own Git repository and initial commit. It uses the existing account login, disables memory, user configuration, subagents and web search, and permits workspace writes. The Windows runs use the unelevated sandbox. CLI behavior and model availability depend on the installed version and account. A reported model name is the requested model, not independent proof of backend identity. Test execution is inferred from CLI events. Earlier pilots without their own Git root are excluded from the primary study.

The JSON-action Qwen interface remains available in `agentlab.study`. Its initial pilots frequently stalled. The direct interface is a different protocol, so scores across interfaces are not an isolated model comparison.

## Analysis

Conditions are shuffled within each task and repetition. Qwen uses matching seeds within each pair, while Codex does not expose a controlled seed here. Report baseline and A/A variation alongside losses and gains. A loss means baseline passed and the variant failed for the same task and repetition. Infrastructure failures are inconclusive. A stopped agent can fail even if its final code happens to satisfy the checks.

Runs on the same task are correlated. Small counts, model nondeterminism, task difficulty and repeated comparisons limit inference. A difference is a candidate for reproduction and inspection, and does not establish a general causal effect. Passing the public checks alone is insufficient.

Each run saves `report.json`, per-condition traces and workspaces under `studies/`. Reports include instructions, hashes, settings and task outcomes. Raw traces may contain local paths and agent output. Review them before sharing.

## Reproduce on this machine

~~~powershell
Set-Location E:\AgentContextLab
$env:TEMP = 'E:\AgentContextLab\tmp'
$env:TMP = $env:TEMP
$python = 'E:\CaptionAuditSmoke\venv\Scripts\python.exe'
& $python -B -m unittest discover -q
& $python -B examples\policy_study\make_variants.py --check
& $python -B examples\direct_study\run.py --trust-repo --trials 2
~~~

The Qwen command requires a compatible local llama.cpp server at `127.0.0.1:19003`. The existing GGUF and server fingerprints are in `model-fingerprints.json`. The GGUF header identifies `qwen2.5-1.5b-instruct`, architecture `qwen2`, with size label `1.8B`. The size label is recorded as supplied by the file.

The recorded Codex verification flag originally detected only explicit file-change events. Many agents edited through shell commands. The optional `--audit-verification` analysis recognizes common shell edits and successful unittest or pytest output. It remains heuristic and may return unknown. Qwen's public check is performed by the harness.

To rebuild real-code fixtures, clone the upstream repositories into `upstream/click` and `upstream/itsdangerous`, check out the revisions above, then run the builders. Builders refuse to overwrite existing fixture directories. Use a new `--output` directory if needed.

~~~powershell
& $python -B examples\click_study\build.py
& $python -B examples\itsdangerous_study\build.py --legacy-policy
& $python -B examples\itsdangerous_study\build.py
& $python -B examples\calibration_study\build.py
& $python -B examples\context_study\build.py
& $python -B examples\integration_study\build.py
& $python -B -m agentlab.study --trust-repo --engine codex --windows-sandbox unelevated --model gpt-6-luna --manifest studies\fixtures\click\measure\manifest.json --trials 2
& $python -B -m agentlab.study_report PATH_TO_REPORT_JSON
~~~

To run the batches, use `run_fixed_studies.ps1` with an engine and suite. For example, `./run_fixed_studies.ps1 -Engine qwen -Suite primary,context,calibration` uses the running local server. `-Engine codex -Suite primary,context,integration` uses the CLI login. These batches can take substantial time and consume account usage.

The Codex command requires a working CLI login. Its temporary isolated CLI home copies the existing login file and is removed when the run exits. Do not publish that file. Check the provider's usage terms before running large batches.

## Order sensitivity and reduction

The display-name reversal was chosen after calibration showed a difference between two rule orders. The reversal and subsequent probes use the same task and acceptance checks. The incumbent and candidate contain identical rule text.

~~~powershell
& $python -B examples\calibration_study\reversal.py
& $python -B examples\direct_study\run.py --trust-repo --manifest studies\fixtures\display-reversal\manifest.json --variants baseline aa reverted --trials 8 --seed 6000
& $python -B examples\calibration_study\reduce_order.py --trust-repo --report PATH_TO_REVERSAL_REPORT
& $python -B examples\calibration_study\probe_swaps.py --trust-repo --report PATH_TO_REVERSAL_REPORT
~~~

The greedy reducer tests adjacent changes toward the incumbent and validates its retained order on separate seeds. The swap probe checks each single pairwise transposition, selects by smallest positional distance among qualifying swaps, and tests the selected swap on fresh seeds. Both are exploratory after case selection. The probe's held-out result and exact instructions are summarized in `RESULTS.md`.

An additional line-edit interface is available in `examples/line_study/run.py` for bounded one-line repairs. Its pilot results did not establish useful long-function performance. The prior full-function Qwen context run is marked aborted and should be excluded from completed-study summaries.

The analysis and evidence exporters live in `examples/study_analysis/`. The optional verification audit uses CLI command output and recognized edit patterns. An interrupted Codex process can leave its temporary login copy under `tmp/`. Inspect and remove only copies belonging to the interrupted run.
