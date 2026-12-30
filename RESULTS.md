# Fixed-policy study results

## Main finding

The selected synthetic Qwen case demonstrates a reproducible order sensitivity. It does not establish a general regression on real repositories.

In the display-name task, `normalize_label` lowercases text while `display_name` trims it and supplies a fallback. The original reordered instructions placed the display-name rule before the normalization rule. Swapping those two rules left every rule and the acceptance tests unchanged. On five fresh held-out seeds, the incumbent passed 5/5 and the swapped version passed 0/5. The model commonly lowercased the display name or called the lowercasing helper.

The case was selected after exploratory calibration. The swap was selected from 15 pairwise swaps using three other seeds. Three swaps met the training threshold. The selected swap was then evaluated on five disjoint seeds. The earlier full-order reversal passed 8/8 incumbent and A/A runs, with 0/8 reverted runs. These are repeated trials on one synthetic task using a constrained function-edit interface.

The exact instruction pair is in `evidence/display-order-baseline.md` and `evidence/display-order-candidate.md`. The compact swap and held-out results are in `evidence/order-reduction-summary.json`.

## Real-code studies

| Study | Completed runs | Result |
|---|---:|---|
| Codex on Click and ItsDangerous | 91 | 91 passed |
| Codex on Click with longer reference context | 14 | 14 passed |
| Codex on two-file Click alignment, grader v2 | 21 | 21 passed |
| Qwen on Click and ItsDangerous | 63 | 26 passed |
| Qwen on synthetic ReceiptFlow | 56 | 2 passed |
| Qwen on separate calibration tasks | 56 | 30 passed |

The Codex runs showed no code-correctness loss in these fixtures. The offline event audit found a successful public-suite check after a recognizable edit in all 126 Codex runs in the three rows above. That audit is heuristic and can miss unusual shell edits or checks.

Qwen solved some task types consistently and failed others across almost every variant. The real-code tasks have a substantial floor effect. The small pass differences cannot support a general real-repository regression claim. The local function-edit interface and the Codex CLI are different protocols, so their scores are not a controlled model comparison.

## Corrections and controls

- The original conflicting-policy experiments are historical smoke tests. A grader expecting an old policy cannot establish a wording regression.
- Early Codex pilots inherited the parent Git repository and were excluded. The main runs used separate Git roots.
- The initial ItsDangerous zero-byte rule was ambiguous. The corrected encode specification explicitly says that zero returns empty bytes. Only the corrected encode runs appear in the table.
- The first Click integration grader rejected reasonable empty-row handling in `write_dl`. The v2 grader allows that relevant method to change and checks nonempty rendering. The table includes only the fresh v2 run.
- The Qwen full-function context study was interrupted after long functions repeatedly hit the output cap. A line-edit pilot also failed to solve the selected long-function cases. These pilots are excluded from the table. The completed long-context results above are Codex runs.

## Evidence

`evidence/fixed-policy-summary.json` contains per-run outcomes, report hashes, grouped counts and the Codex verification audit. Full reports and traces remain under `studies/` on the original machine and are ignored by Git. The JSON records relative paths and hashes for review.

The greedy order reducer found a local stopping point at eight pairwise inversions from the incumbent. Its held-out result was 5/5 incumbent versus 1/5 candidate. The exhaustive single-transposition probe found the simpler swap described above. The greedy result is not a proof of global minimality.

The reported Codex model is the requested CLI model. No independent backend identity was available. Qwen used the local GGUF identified in `STUDY.md`. All trials used trusted local fixtures. Review the source and protocol before applying this finding to other repositories or models.
