# Cost reduction results

We ran 111 Codex sessions across six historical tasks in the MCP and OpenAI Python SDK repositories. Two five-trial follow-ups focused on modern HTTP after the initial results raised a quality concern. Each run used a fresh repository and the same full-guide companion file. All runs completed and no tracked guidance files were modified by the agents.

## Root guidance

The counts use `o200k_base` as a proxy. They measure root text only. Codex's exact tokenizer is unverified.

| Guide | Original | Candidate | Reduction |
|---|---:|---:|---:|
| MCP compact | 2,207 | 367 | 83% |
| MCP inline | 2,207 | 521 | 76% |
| OpenAI compact | 908 | 304 | 67% |

## Actual session usage

The first compact guide covered six tasks with three trials per condition. It passed 10/18 versus 12/18 for the original and 11/18 for the identical control. Total reported input increased 12.9% versus the original. Uncached input increased 3.1% and output increased 5.4%. The compact guide mentioned the full guide in commands in 11/18 runs. The visible command-output token proxy also increased from 413,962 to 440,577. This supports the possibility that extra context retrieval and agent work offset root savings. It does not isolate their causal contribution.

The MCP inline guide included routine details directly. It did not mention the companion file in command events in the nine compact runs. Results from its three-task pilot and separate HTTP follow-up appear below. Input and output are CLI-reported session totals.

| Batch | Original pass | A/A pass | Inline pass | Inline input vs original | Uncached input vs original | Output vs original |
|---|---:|---:|---:|---:|---:|---:|
| Three-task pilot | 9/9 | 9/9 | 7/9 | −7.8% | −10.9% | +14.8% |
| HTTP follow-up | 4/5 | 4/5 | 5/5 | −11.0% | −21.8% | −1.8% |

Both inline pilot losses occurred on modern HTTP. The follow-up did not reproduce them. The identical control disagreed with the original twice in the follow-up, indicating substantial run variation. Inline total input was 2.6% higher than A/A in the pilot and 4.6% higher in the follow-up. The original-versus-inline savings therefore need further validation against normal variation.

The first compact guide's HTTP follow-up passed 5/5 versus 4/5 for both original and A/A. It used 41.3% more total input and 19.9% more uncached input than the original. It offers no demonstrated session-cost benefit in that follow-up.

## Pricing and decision

Cached input is part of total input. The analyzer separates uncached input, cached input and output. For the inline pilot, the candidate used 36,146 fewer uncached tokens and 557,086 fewer cached tokens, with 5,883 more output tokens. At per-token rates U, C and O, the candidate is cheaper when `36,146 U + 557,086 C > 5,883 O`. Actual billing depends on the account and model. No current prices are assumed.

Keep the inline guide as an opt-in experiment. Root-token savings are real under the proxy, and some session totals improved. The quality sample and A/A variation prevent a reliable claim of lower production cost at equivalent quality. Test on more independent tasks and compare against A/A before deploying. Avoid automatically rewriting arbitrary guides.

See [COST_STUDY.md](COST_STUDY.md) for reproduction. Scores are in [COST_SCORE.json](COST_SCORE.json), [COST_INLINE_SCORE.json](COST_INLINE_SCORE.json), [COST_HTTP_CONFIRM_SCORE.json](COST_HTTP_CONFIRM_SCORE.json) and [COST_INLINE_HTTP_CONFIRM_SCORE.json](COST_INLINE_HTTP_CONFIRM_SCORE.json). [COST_DIAGNOSTICS.json](COST_DIAGNOSTICS.json) and [COST_INLINE_DIAGNOSTICS.json](COST_INLINE_DIAGNOSTICS.json) summarize visible command output using the tokenizer proxy.
