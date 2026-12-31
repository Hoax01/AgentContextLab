# Cost study for routed repository guidance

The study compares the original root `AGENTS.md`, an identical control and a manually shortened guide. The compact guide retains common rules and points to the original in `.agent-guidance/full.md` for detailed topics. Every condition receives the same companion file. The guide is a prototype for these repositories, not a general-purpose rewriter.

## Measurements

`measure.py` counts root-guide tokens with `tiktoken`'s `o200k_base` encoding. This is a proxy because the Codex model's exact tokenizer is unverified. It measures the initial guide text only. The Codex CLI reports session-wide input, cached input and output tokens. The study reports those separately and records elapsed time, test outcomes and references to the companion file in command events.

Input includes cached input. The analyzer subtracts cached input to obtain uncached input. It does not assume that every token has the same price. Optional `--rates` accepts three user-supplied prices per million uncached input, cached input and output tokens. These produce hypothetical costs. Account usage and billing may differ.

The first batch uses six historical tasks with three trials per condition in randomized order. A separate five-trial follow-up on modern HTTP investigates a possible quality loss. The inline MCP candidate has its own three-task pilot and five-trial HTTP follow-up. Codex seeds are uncontrolled. The historical graders and isolated full snapshots are described in [FULL_STUDY.md](FULL_STUDY.md).

## Reproduce

Prepare `tmp/env-sdk`, `tmp/env-openai`, the source checkouts and the full-study fixtures as described in [FULL_STUDY.md](FULL_STUDY.md). The cost runner expects `studies/full-v1` and `studies/full-wave2`. Build and prepare them if absent.

```powershell
Set-Location E:\AgentContextLab
$env:TEMP = 'E:\AgentContextLab\tmp'
$env:TMP = $env:TEMP
$python = 'E:\CaptionAuditSmoke\venv\Scripts\python.exe'
# Run these only if the fixture directories do not already exist.
& $python -B examples/full_study/build.py --output studies/full-v1 --cases headers elicitation cancellation tagged_union
& $python -B examples/full_study/prepare_git.py studies/full-v1
& $python -B examples/full_study/build.py --output studies/full-wave2 --cases modern_http billing_probe
& $python -B examples/full_study/prepare_git.py studies/full-wave2

& $python -B examples/cost_study/run.py --output studies/cost-all --trials 3 --trust-repo
& $python -B examples/cost_study/run.py --output studies/cost-http-followup --cases modern_http --trials 5 --trust-repo
& $python -B examples/cost_study/run.py --output studies/cost-inline --cases headers elicitation modern_http --candidate-guide examples/cost_study/guides/sdk-inline.md --trials 3 --trust-repo
& $python -B examples/cost_study/run.py --output studies/cost-inline-followup --cases modern_http --candidate-guide examples/cost_study/guides/sdk-inline.md --trials 5 --trust-repo
& $python -B examples/cost_study/analyze.py studies/cost-all --output studies/cost-scores.json
& $python -B examples/cost_study/analyze.py studies/cost-http-followup --trials 5 --output studies/cost-http-scores.json
& $python -B examples/cost_study/analyze.py studies/cost-inline --output studies/cost-inline-scores.json
& $python -B examples/cost_study/analyze.py studies/cost-inline-followup --trials 5 --output studies/cost-inline-followup-scores.json
```

For the proxy token count, install `tiktoken==0.14.0` in an isolated environment and run `measure.py --output PATH`. Set `TIKTOKEN_CACHE_DIR` to a folder on E: for the first vocabulary download. Codex sessions consume account usage. Run only trusted repositories because grading executes generated code.

To inspect hypothetical pricing, add `--rates UNCACHED CACHED OUTPUT` to the analyzer with prices per million tokens. `diagnose.py` uses the same tokenizer proxy to summarize visible command output and companion-file mentions.

## Limitations

The task sample is small, and some original runs fail consistently. A shorter root guide can omit important details or cause the agent to read the full guide. The companion-file count records command mentions, which do not prove a successful read. Agent actions and caching vary across sessions. Compare quality and token usage together before adopting a candidate.
