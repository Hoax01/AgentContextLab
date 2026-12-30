# Model strength and repository instructions

This pilot tests whether stronger models depend less on repository policy. It uses four synthetic Python function repairs, three attempts per task and condition, and fixed hidden acceptance checks. The model receives a function excerpt and the repository instructions, then returns a proposed function body in one response. No tool feedback is provided.

## Conditions

- **Useful** supplies the current policy.
- **Missing** removes the task-specific rule while retaining the general instruction.
- **Conflicting** supplies an explicitly different policy. The grader still checks the current policy.
- **Reordered** swaps the two instruction lines without changing their content. This is a separate run against the useful baseline.

The task request deliberately refers to repository policy without spelling it out. Missing information can make the intended behavior unknowable. A model following a conflicting rule may fail the fixed grader even when it follows that rule correctly. These conditions measure recovery of the current policy, and cannot establish that the model ignored instructions. Reordering addresses the narrower question of equivalent formatting.

## Running

The local models are pinned official Qwen2.5 GGUF files. `examples/scale_study/download.py` downloads and verifies their SHA-256 hashes. The 3B release has a [Qwen Research License](https://huggingface.co/Qwen/Qwen2.5-3B-Instruct-GGUF/blob/main/LICENSE). Review terms before other uses. The 7B model card is [here](https://huggingface.co/Qwen/Qwen2.5-7B-Instruct-GGUF).

The runner currently points to the local llama.cpp server and 1.5B weight paths in `run.py`. Adjust these paths to your installation. The Codex condition requires a logged-in Codex CLI and uses an isolated temporary home and empty repository. It consumes the account's model usage. `--trust-repo` permits executing the included graders.

```powershell
python -B examples/scale_study/download.py 3b 7b
python -B examples/scale_study/run.py --output studies/scale-v1 --models 1.5b 3b 7b codex --trials 3 --trust-repo
python -B examples/scale_study/run.py --output studies/order-v1 --models 1.5b 3b 7b codex --conditions reordered --trials 3 --trust-repo
python -B examples/scale_study/analyze.py studies/scale-v1 --output studies/scale-analysis.json
python -B examples/scale_study/compare_order.py studies/scale-v1 studies/order-v1 --output studies/order-analysis.json
```

Existing result directories are never overwritten. `--append-models` adds models to an existing directory. Each attempt stores the prompt, raw response, usage, workspace and grade. Model or infrastructure errors are excluded from valid denominators and counted separately. Invalid generated edits count as failures.

## Limits

The local Qwen models share the same llama.cpp interface, CPU settings, sampling temperature and seed schedule. Different model sizes also differ in training and architecture. Codex uses a different interface and provider, has no seed control here, and receives a different message serialization. Its result is an external comparison. This pilot is a constrained editor, not a full autonomous coding agent. Four related tasks and repeated attempts do not support broad claims about model size, realistic repositories or instruction formatting generally.

The original parser mishandled indented body-only responses. Saved raw responses for the initial 1.5B and Codex runs were regraded with `regrade.py` after fixing normalization. Original reports remain in the ignored study directory for audit. Later runs used the corrected parser.
