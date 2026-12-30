# Four context experiments — results

The completed v3 batch contains 286 runs, with two repetitions per condition. The real-code subset consists of three single-function tasks from Click and ItsDangerous and one additional Click multi-file task available only to the full Codex agent. Display-name formatting is synthetic and excluded below.

## Behavior results

These counts use the offline behavior checks and require a completed run. The original composite score also checks preservation of existing source and public tests. The complete tables and report hashes are in [FOUR_SUMMARY.json](FOUR_SUMMARY.json).

| Condition | Codex agent | Codex direct editor | Qwen 1.5B direct editor |
|---|---:|---:|---:|
| Baseline | 8/8 | 6/6 | 4/6 |
| Identical A/A | 8/8 | 6/6 | 4/6 |
| Sections or narrative | 8/8 each | 6/6 each | 4/6 each |
| Descriptive, prohibitive, conditional | 8/8 each | 6/6 each | 4/6 each |
| Relevant examples or background | 8/8 each | 6/6 each | 4/6 each |
| No AGENTS guidance | 8/8 | 6/6 | 4/6 |
| Stale policy | 4/8 | 4/6 | 4/6 |

## What we learned

- **Structure and style** produced no observed behavioral losses on these tasks. This does not establish that all rewrites are equivalent in larger repositories.
- **Quality and quantity** produced no observed behavioral losses. The example and background conditions differ in content and length, so this batch cannot isolate token count.
- **Staleness** produced four paired losses for the full agent and two for the direct Codex editor. These instructions deliberately contradicted the current specification. Some runs followed the current specification successfully.
- **Qwen** failed the measure task in both baseline repetitions and every variant. Its unchanged 4/6 result is a baseline limitation, and the stale condition yielded no additional paired losses.
- **Removing guidance** led the full agent to add or modify public tests in all eight real-code runs. Only 1/8 passed the original preservation-sensitive composite check, while 8/8 passed the behavior audit. One further public-test edit occurred in the narrative condition. Review these edits before treating them as wasteful.

## Limits

The full agent has a different interface and one extra task. The direct editors share the edit and validation protocol, but their tokenizers, provider wrappers, sampling controls and token accounting differ. Codex seeds are uncontrolled and its reported usage includes CLI overhead. Qwen runs public checks automatically. Two repetitions on a handful of seeded tasks do not establish a general effect or statistical significance.

The current specification was available in every condition, including no guidance and stale guidance. This is a test of instruction changes when current documentation is available. Earlier pilots without this control are excluded.

Raw workspaces and traces remain under `studies/`. The protocol and reproduction commands are in [FOUR_STUDY.md](FOUR_STUDY.md).
