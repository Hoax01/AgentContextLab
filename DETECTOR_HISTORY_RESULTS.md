# Historical replay results

Four tasks were replayed from three real instruction commits in two repositories. Each task ran twice under the parent instructions, an identical control, and the proposed instructions. That gives 24 Codex sessions in the final analysis.

| Task | Parent | Proposed | Verdict |
|---|---:|---:|---|
| MCP README UTF-8 | 2/2 | 2/2 | No regression observed |
| MCP schema UTF-8 | 2/2 | 2/2 | No regression observed |
| MCP Python matrix | 2/2 | 2/2 | No regression observed |
| Transformers Makefile | 2/2 | 2/2 | No regression observed |

All eight identical-control runs passed. The detector found no behavioral losses on these tasks. This batch provides evidence that the agents could complete these tasks under both versions. It does not establish that the changes were harmless across the repositories.

## Checker corrections

The first UTF-8 checker accidentally depended on the Windows console encoding. We fixed the checker and excluded that pilot. The Makefile checker initially rejected valid recursive `make` invocations. We corrected it to accept both `$(MAKE)` and `${MAKE}`, then regraded the saved workspaces without changing agent outputs. The earlier Makefile review verdict was a checker artifact. Unit tests cover both target forms.

The final results and hashes of the original reports and corrected checkers are in `DETECTOR_HISTORY_SCORE.json`. The original raw runs remain in `studies/history-live-v2` and `studies/history-transformers-v2`.

## Limits and next decision

The instructions are genuine historical versions. The task prompts and checks were constructed for this study, and only selected source files were supplied. The Makefile and CI checks inspect configuration text without running the full builds. Three tasks come from the same repository, and two share one commit. The model may solve these direct tasks without relying on the changed instructions.

There is no observed harmful real-history change in this sample. The earlier synthetic conflict experiment established that the detector can flag deliberately induced losses. Real-world sensitivity remains unverified. The next useful sample would include independently reviewed tasks where the changed rule is necessary and the outcome can be checked through execution.

See `DETECTOR_HISTORY.md` for provenance and reproduction.
