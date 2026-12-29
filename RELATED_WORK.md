# Related work

## Closest overlap

- [Evaluating AGENTS.md: Are Repository-Level Context Files Helpful for Coding Agents?](https://arxiv.org/abs/2602.11988) evaluates context-file conditions across agents and tasks, including developer-written files. It measures task success and inference cost. This establishes substantial overlap with the evaluation premise.
- [When Instruction Files Go Stale: Documentation Debt and Hidden Cost in Coding Agents](https://arxiv.org/abs/2611.09802) holds code and tasks fixed while comparing stale, corrected and removed instructions. Its authors analyze tool trajectories and costs. Comparing instruction versions and tracing their effects is already studied.
- [AGENTS.md Testing Before You Trust a Change](https://moxiedocs.com/blog/agents-md-testing) describes separate worktrees, fixed task prompts, observable acceptance criteria and controls for instruction changes. This is practical guidance with direct overlap in workflow.

## Working scope

The proposed contribution is a small local tool that compares a specific instruction diff under a fixed inference budget, preserves paired traces, and attempts to reduce a reproduced failure to a smaller instruction change. The prototype also supports nested instruction files and task-clustered summaries.

This is an engineering differentiation hypothesis. The search does not establish that no existing tool offers the same combination. The current reducer is single-seed and its output requires independent validation. A defensible project demonstration needs a reproducible example, a comparison with available tools, and evidence that reduction helps a reviewer identify the relevant change.
