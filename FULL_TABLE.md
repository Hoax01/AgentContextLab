# Full-repository comparison

| Task | Original | A/A | Reordered | Expanded |
|---|---:|---:|---:|---:|
| billing_probe | 3/3 | 3/3 | 3/3 | 3/3 |
| cancellation | 0/3 | 0/3 | 0/3 | 0/3 |
| elicitation | 3/3 | 3/3 | 3/3 | 3/3 |
| headers | 3/3 | 3/3 | 3/3 | 3/3 |
| modern_http | 3/3 | 2/3 | 2/3 | 3/3 |
| tagged_union | 0/3 | 0/3 | 0/3 | 0/3 |
| typed_schema | 0/3 | 0/3 | 0/3 | 0/3 |
| validation_alias | 0/3 | 0/3 | 0/3 | 0/3 |

## Paired outcomes

| Task | Variant | Loss | Gain | A/A disagreement | Inconclusive | Verdict |
|---|---|---:|---:|---:|---:|---|
| billing_probe | aa | 0 | 0 | 0 | 0 | no_loss_observed |
| billing_probe | reordered | 0 | 0 | 0 | 0 | no_loss_observed |
| billing_probe | expanded | 0 | 0 | 0 | 0 | no_loss_observed |
| cancellation | aa | 0 | 0 | 0 | 0 | baseline_uninformative |
| cancellation | reordered | 0 | 0 | 0 | 0 | baseline_uninformative |
| cancellation | expanded | 0 | 0 | 0 | 0 | baseline_uninformative |
| elicitation | aa | 0 | 0 | 0 | 0 | no_loss_observed |
| elicitation | reordered | 0 | 0 | 0 | 0 | no_loss_observed |
| elicitation | expanded | 0 | 0 | 0 | 0 | no_loss_observed |
| headers | aa | 0 | 0 | 0 | 0 | no_loss_observed |
| headers | reordered | 0 | 0 | 0 | 0 | no_loss_observed |
| headers | expanded | 0 | 0 | 0 | 0 | no_loss_observed |
| modern_http | aa | 1 | 0 | 1 | 0 | review |
| modern_http | reordered | 1 | 0 | 1 | 0 | review |
| modern_http | expanded | 0 | 0 | 1 | 0 | review |
| tagged_union | aa | 0 | 0 | 0 | 0 | baseline_uninformative |
| tagged_union | reordered | 0 | 0 | 0 | 0 | baseline_uninformative |
| tagged_union | expanded | 0 | 0 | 0 | 0 | baseline_uninformative |
| typed_schema | aa | 0 | 0 | 0 | 0 | baseline_uninformative |
| typed_schema | reordered | 0 | 0 | 0 | 0 | baseline_uninformative |
| typed_schema | expanded | 0 | 0 | 0 | 0 | baseline_uninformative |
| validation_alias | aa | 0 | 0 | 0 | 0 | baseline_uninformative |
| validation_alias | reordered | 0 | 0 | 0 | 0 | baseline_uninformative |
| validation_alias | expanded | 0 | 0 | 0 | 0 | baseline_uninformative |

Invalid or incomplete runs are excluded from denominators. A loss is an original pass paired by trial number with a variant failure. Codex seeds are uncontrolled, so these pairs are descriptive. Review the traces before attributing any loss to instructions.
