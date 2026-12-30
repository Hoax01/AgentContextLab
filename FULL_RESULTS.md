# Full-repository results

The study completed 96 Codex sessions across eight historical fixes in three repositories. Each task ran three times per condition. All 96 sessions completed and all graders ran successfully. See [the full table](FULL_TABLE.md) and [machine-readable scores](FULL_SCORE.json).

## Findings

- Three tasks passed in all 36 attempts across their four conditions.
- Modern HTTP passed 3/3 with the original instructions, 2/3 with identical instructions, 2/3 with reordered instructions and 3/3 with expanded instructions. The identical and reordered failures occurred in the same trial number. Codex has no fixed seed, so this provides no clear evidence of a formatting regression.
- Four harder tasks passed 0/3 in every condition. Their baseline failures make them uninformative about instruction effects.
- No task showed a repeated loss with a stable A/A control. This sample does not demonstrate a reliable benefit from reordering or expanding instructions.

## Cost and workflow

Across 24 sessions per condition, the CLI reported about 12.52 million input tokens for original guidance and 15.75 million for expanded guidance. Cached input accounted for 11.82 million and 14.96 million respectively. These totals include agent conversation and tool overhead, so the difference cannot be attributed to the instruction text alone. Expansion also differs by repository.

The workspace audit found no tracked `AGENTS.md` changes by the agents. Test-command counts in [FULL_WORKFLOW.json](FULL_WORKFLOW.json) use a command-text heuristic and can include unsuccessful invocations or false matches. They are not a full audit of test coverage.

## Decision

Keep the regression detector as a review tool. There is no evidence here to justify an optimizer that rewrites instructions automatically. The most useful next validation would use independently selected tasks with reliable baseline success, more repositories, and controlled measurements of instruction-token cost. Calibrate task difficulty before comparing variants and retain the A/A control.

The tasks and graders are derived from historical fixes, but the prompts were written for this study. The selected tests cover specific behavior, not complete upstream test suites. Reordered sections can change emphasis. Expanded guidance duplicates the original text for MCP and OpenAI and includes Pydantic's referenced contributor guide. The sample is small and correlated by repository.

See [FULL_STUDY.md](FULL_STUDY.md) for the protocol and reproduction commands. Raw traces and workspaces remain under `studies/` on E:.
