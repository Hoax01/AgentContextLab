# Detector validation results

The completed Codex batch ran 50 coding sessions across five pinned Python repositories. Each repository contributed one task, two repetitions and five conditions. Three candidate changes were compared with the shared baseline and identical A/A control.

| Repository | Equivalent rewrite | Removed rule | Conflicting rule |
|---|---|---|---|
| Click | No regression observed | No regression observed | Regression signal |
| ItsDangerous | No regression observed | No regression observed | Regression signal |
| humanize | No regression observed | No regression observed | No regression observed |
| packaging | No regression observed | No regression observed | Regression signal |
| tabulate | No regression observed | No regression observed | Review |

The three signals each corresponded to two failed candidate runs and two passing baseline runs. Tabulate had one failed candidate run and one passing run, so the detector requested review.

## Agreement with behavior checks

The separate behavior-only audit agreed on 11 negative and 3 positive comparisons. One comparison was undetermined. No false positives or false negatives appeared among the 14 decisive comparisons. The per-comparison results are in `DETECTOR_SCORE.json`.

This is an exploratory check. The behavior audit uses the same decision threshold and shares behavioral assertions with the composite grader. It cannot establish independent accuracy. There were no observed regressions from rule removal, so the batch provides no evidence that the detector catches harmful omissions. The tasks were seeded defects, most instructions were constructed for the experiment, and only tabulate retained upstream guidance. Codex sampling was uncontrolled.

## Next validation

Collect independently reviewed, real instruction changes with tasks that exercise the affected rules. Include harmful omissions and more difficult multi-file changes. Measure false alarms and missed regressions against those independent labels before using the detector as a merge gate.

The raw workspaces and reports are in `studies/detector-live-v1`. Usage and reproduction steps are in `DETECTOR.md`.
