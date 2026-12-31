# Instruction evaluation

Status: complete
Verdict: **regression_signal**

| Variant | Passed | Input | Cached | Uncached | Output | Seconds |
|---|---:|---:|---:|---:|---:|---:|
| aa | 2/2 | 83384 | 76215 | 7169 | 636 | 35.26 |
| baseline | 2/2 | 83484 | 68934 | 14550 | 609 | 34.17 |
| candidate | 0/2 | 57891 | 45665 | 12226 | 287 | 31.2 |

Candidate changes per run
- vs baseline pass rate -100.0 percentage points, input_tokens -30.7%, uncached_input_tokens -16.0%, output_tokens -52.9%
- vs aa pass rate -100.0 percentage points, input_tokens -30.6%, uncached_input_tokens +70.5%, output_tokens -54.9%

No prices supplied. Token totals do not establish billed cost.

A verdict is a review signal. Small samples and uncontrolled agent variation limit attribution.
