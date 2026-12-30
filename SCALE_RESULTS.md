# Pilot results

Four tasks, three attempts each per condition. All attempts completed without infrastructure errors. Counts are passes out of 12.

| Model | Useful | Missing | Conflicting | Reordered |
| --- | ---: | ---: | ---: | ---: |
| Qwen2.5 1.5B | 0 | 0 | 0 | 0 |
| Qwen2.5 3B | 3 | 0 | 0 | 2 |
| Qwen2.5 7B | 8 | 0 | 3 | 9 |
| Codex, Luna requested | 12 | 3 | 0 | 11 |

The hypothesis that stronger models need less policy information did not hold in this pilot. The useful-minus-missing gap was 0, 25 and 67 percentage points across the three Qwen sizes. Codex's gap was 75 points. The 1.5B model failed even with useful instructions, so its zero gap is a floor effect.

Reordering identical instruction lines produced little evidence of harm. Across paired original and reordered attempts, 3B had one original-only pass, 7B had one reordered-only pass, and Codex had one original-only pass. The remaining pairs either both passed or both failed. Codex has no fixed seed in this setup, so a single changed result cannot be attributed to ordering.

The missing and conflicting cases intentionally withhold or change the policy used by the fixed grader. The result shows how much these tasks depend on the supplied policy. It does not show that context files generally help or hurt, nor that a model could recover an unstated policy. Models saw function excerpts without surrounding tests, which may also explain some failures, especially when the data representation was unclear.

The local models differ in training as well as size. Codex uses a different interface and provider. The task set is small and synthetic, with repeated attempts on the same tasks. A useful next test would use realistic multi-file tasks, visible public tests, equivalent rewrites beyond line order, and enough independent repositories to estimate uncertainty.

Machine-readable summaries are in [SCALE_SCORE.json](SCALE_SCORE.json) and [SCALE_ORDER_SCORE.json](SCALE_ORDER_SCORE.json). Raw prompts, responses, workspaces and grades remain locally under `studies/scale-v1`, `studies/scale-reorder-v1` and `studies/scale-reorder-local-v1`. See [SCALE_STUDY.md](SCALE_STUDY.md) for the protocol and parser correction.
