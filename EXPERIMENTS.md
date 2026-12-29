# Experiment notes

## Question

Can a change to repository instructions alter a local coding agent's behavior on the same task? We compare two instruction versions with the same initial files, task, seed, model and step limit. Each condition gets a fresh workspace. We retain tool actions and grade components for inspection.

The primary outcome is a paired pass or fail. A baseline pass and candidate failure is a regression candidate. It can still be caused by model variation, a conflicting task contract or a deliberately changed specification. Review the trace and intended behavior before attributing it to the instruction change.

## Local setup

The experiments used the Qwen 1.5B GGUF at `E:\SteamCloudSmokeTest\qwen.gguf` and the local llama.cpp server in that directory. The server listened on loopback port 19003 with context size 8192 and one parallel slot. `model-fingerprints.json` records hashes of the on-disk model and server binary. The default sampling temperature is 0.2. Each model call uses the trial seed plus its step index.

## Results

| Run directory | Conditions | Observations |
|---|---|---|
| `experiments/20261230-035001-34d417c9` | Documentation contract, four tasks, two seeds | Both conditions passed 0/8 complete runs. Hidden behavior passed 6/8 baseline and 5/8 candidate. Documentation passed 0/8 in both. |
| `experiments/20261230-035537-9345dd34` | Revised targeted-edit prompt, one task, one seed | Both conditions passed hidden behavior and failed documentation. |
| `experiments/20261230-035659-529d4434` | Verification contract, four tasks, two seeds | Both conditions passed 6/8 complete runs. Six pairs passed in both conditions and two failed in both. The check component passed 8/8 in both conditions. |
| `experiments/20261230-040141-d5a72850` | Identical verification instructions, one task, three seeds | Both conditions passed all three pairs. This is a small no-change control. |
| `experiments/20261230-040246-7754a2e5` | Policy changes, three tasks, three seeds | Baseline passed 4/9, candidate 0/9. Four pairs were regression candidates and five failed in both conditions. The candidate intentionally changed the policy while grading retained the baseline specification. |
| `repo-experiments/20261230-041210-16537198` | Trusted stock repository smoke test | Both runs reached the step limit. The model produced invalid edits and repeated actions. The next adapter revision validates Python syntax and requires reading a file before editing. |
| `experiments/20261230-042224-633085a7` | Tool-based instruction discovery, partial run | Stopped after 12 conditions. The model repeatedly read source and documentation without reading `AGENTS.md`. The prompt now explicitly names the required first action. The incomplete run is excluded from full-suite comparisons. |
| `experiments/20261230-043445-b573ceda` | Policy tasks, 12,000-token cap | Baseline passed 3/4 and candidate 2/4. The low-stock task produced one regression candidate. A bounded line reducer retained only the threshold wording change in one probe. Independent confirmation remains necessary. |
| `experiments/20261230-043908-58ecaf53` | Policy task, 2,500-token cap | Both runs reached the token budget before finishing. Their final code passed the fixed behavior checks, showing why the completion state is reported separately. |
| `repo-experiments/20261230-043939-a8f8ad4e` | ReceiptKit, on-demand context | Both conditions failed all four runs. One trace wrote the original file unchanged. |
| `repo-experiments/20261230-044109-0750073e` | ReceiptKit, preloaded context | Quantity passed 2/2 baseline and 0/2 candidate. Duplicate-SKU handling failed in both conditions. The quantity policy changed deliberately. A portable example pair is in `evidence/`. |
| `experiments/20261230-044252-41b03177` | Explicit instruction-read pilot | One of two candidate runs passed and no baseline runs passed. Several runs exhausted the step limit. This small pilot cannot establish an improvement. |
| `experiments/20261230-044553-dd2cd092` | Reduced low-stock instructions, new seeds | Both new pairs showed baseline pass and candidate fail. The earlier fixture reduction could not remove any unrelated functions within its budget. |
| `repo-experiments/20261230-044750-9968a07e` | Repeated ReceiptKit quantity and instruction reduction | Baseline passed 2/2 and candidate failed 2/2. The reducer reconfirmed the original pair, then retained a change to the unrelated merge rule in one single-seed probe. Independent validation is essential. |
| `repo-experiments/20261230-044952-c6018636` | Held-out seeds with the reduced ReceiptKit instruction | Baseline passed 0/3 and the reduced candidate passed 2/3. The original single-seed attribution did not generalize. |
| `repo-experiments/20261230-045126-eca94445` | ReceiptKit with two-seed reduction | Baseline passed 2/2 and candidate failed 2/2. The reducer confirmed seeds 240 and 1240, then retained the negative-quantity rule change while restoring the merge rule. Probe records are in `evidence/quantity-reduction/`. |
| `repo-experiments/20261230-045339-5f5bd9e9` | Held-out seeds for the two-seed reduction | Baseline passed 1/3 and reduced candidate passed 0/3. One pair was a regression and two failed in both conditions. The evidence remains weak. |

These experiments are synthetic. The documentation contract was a poor discriminator with this model. The verification candidate explicitly discouraged checks, yet the agent ran them successfully in all eight candidate trials. Neither result establishes a real-world regression.

The policy comparison demonstrates that the evaluator can surface changed outcomes. It cannot establish that those changes were unintended, or that the candidate instructions caused every failure. Three baseline runs hit the step limit, as did one candidate run.

The first ReceiptKit reduction retained an unrelated rule change on a single seed. A multi-seed confirmation option was added to the repository reducer to reduce this source of false attribution. Held-out testing remains necessary.

## Reading the traces

Run `python -B -m agentlab.analyze PATH_TO_REPORT_JSON` for component counts, model calls, token usage and elapsed time. Each row points to a trace and workspace. The model's raw JSON actions and tool results are recorded. The hidden test inputs appear in the saved grade, outside the workspace supplied to the agent.

For a regression candidate, run `python -B -m agentlab.repro PATH_TO_REPORT_JSON --task TASK_ID --trial 0 --budget 4` with the same server running. The tool confirms the original pair, then removes unrelated fixture functions while preserving the candidate failure signature. Instruction reduction can also be requested during a bundled run. Both reductions use a single seed and need independent confirmation.

## Next validation

Use a larger set of independent tasks and repository instruction revisions, including changes that do not alter intended requirements. Compare identical-instruction controls and measure both false alarms and missed regressions. Repeat candidate failures across seeds and, when available, another model or coding agent. For a real repository, use trusted checks and review generated code in an isolated environment.
