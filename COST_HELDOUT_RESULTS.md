# Held-out MCP inline-guide validation

## Decision

Keep the inline guide opt-in. On four additional historical MCP SDK tasks it reduced reported session tokens against both controls, but passed one fewer trial than the original guide. The identical control also passed one fewer. This supports a possible efficiency benefit and leaves quality equivalence unproven.

## Design

The candidate was the unchanged `examples/cost_study/guides/sdk-inline.md` from the prior study. Each task used its own historical root AGENTS.md as the original and identical A/A control. All three conditions had the same full original guide at `.agent-guidance/full.md`. Each condition ran three independent Codex CLI sessions with gpt-6-luna, a fresh repository copy and isolated configuration. The schedule was shuffled with seed 9417 and split across two workers. All 36 sessions completed and all graders returned a valid result. Graders were checked against the historical parent and fix before model runs.

| Task | Original | Identical A/A | Inline |
|---|---:|---:|---:|
| Binary HTTP resource | 3/3 | 2/3 | 2/3 |
| Path-less issuer | 3/3 | 3/3 | 3/3 |
| Tool header annotation | 2/3 | 2/3 | 2/3 |
| Tool name newline | 3/3 | 3/3 | 3/3 |
| Total | 11/12 | 10/12 | 10/12 |

The binary-resource failure in both A/A and inline served binary data as text. All three conditions had one tool-header failure involving exact error-message wording. That grader is stricter than the task prompt about the precise wording. The tool-name grader covers two newline cases for names, although the prompt also mentions URI templates. These are limits on what the pass counts establish.

## Usage

| Condition | Total input | Cached input | Uncached input | Output |
|---|---:|---:|---:|---:|
| Original | 7,313,608 | 6,888,209 | 425,399 | 41,994 |
| A/A | 7,368,493 | 6,977,581 | 390,912 | 40,774 |
| Inline | 6,523,738 | 6,159,940 | 363,798 | 39,960 |

Inline used 10.8% less total input, 14.5% less uncached input and 4.8% less output than original. Against A/A the reductions were 11.5%, 6.9% and 2.0%, respectively. Cached input is included in total input. At per-token rates U, C and O, the observed savings versus original are 61,601 U + 728,269 C + 2,034 O. No account-specific prices or billing savings are assumed.

This is a small, single-repository, single-model sample. The run does not establish quality noninferiority or generalize to arbitrary repositories. Both controls and candidate vary across runs. Retain the original guide for default use and offer the reviewed inline guide as an experiment.

## Reproduction

The pinned commits, prompts and test selectors are in `examples/cost_study/build_heldout.py`. With the local SDK history and SDK test environment available, build and prepare the fixtures, then validate them using the existing full-study tools.

```powershell
python -B examples/cost_study/build_heldout.py --output studies/cost-heldout-v2
python -B examples/full_study/prepare_git.py studies/cost-heldout-v2
python -B examples/full_study/validate.py studies/cost-heldout-v2
python -B examples/cost_study/run.py --fixtures studies/cost-heldout-v2 --candidate-guide examples/cost_study/guides/sdk-inline.md --trials 3 --trust-repo --output studies/cost-heldout-a --cases binary_resource issuer
python -B examples/cost_study/run.py --fixtures studies/cost-heldout-v2 --candidate-guide examples/cost_study/guides/sdk-inline.md --trials 3 --trust-repo --output studies/cost-heldout-b --cases tool_header tool_name
python -B examples/cost_study/analyze.py studies/cost-heldout-a studies/cost-heldout-b --output COST_HELDOUT_SCORE.json
```

The measured aggregate and paired outcomes are in [COST_HELDOUT_SCORE.json](COST_HELDOUT_SCORE.json). Raw traces and snapshots remain in the ignored `studies/` directory.
