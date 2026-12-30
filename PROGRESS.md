# Project progress

## 2026-12-30

- Built a local paired coding-agent experiment for changes to `AGENTS.md`. Each condition gets a fresh workspace, the same task and seed, and a bounded JSON tool loop.
- Added four synthetic behavior tasks, public and hidden cases, preservation checks, and a separate contract for running checks after the final edit.
- Added raw traces, per-run workspaces, paired summaries, checkpointed JSON reports, and optional bounded instruction and fixture reduction.
- Local Qwen 1.5B smoke tests showed correct source edits can coexist with missed documentation changes. A deliberately conflicting instruction is a test fixture, not evidence of broad real-world impact.
- A 4-task, 2-seed paired run is in `experiments/20261230-035001-34d417c9`. Its report is checkpointed after each run. Inspect `report.json` for current status and individual `trace.json` files for evidence.
- The first observed baseline trace wrote an unchanged documentation file. The next harness version removes the full-file write example from the model prompt and emphasizes targeted replacements. Results from different prompt versions must be kept separate.
- Added harness fingerprints for future reports. Existing runs predate that field.
- The worker accepts a narrow pure-function AST subset and has a timeout. It is not an operating-system security sandbox. Use trusted fixtures only.
- The full docs run completed with 0/8 complete passes in each condition. Hidden behavior passed 6/8 baseline and 5/8 candidate. Documentation passed 0/8 in both. The revised prompt also missed documentation in the single remaining-days pilot.
- Added a trusted local repository adapter with explicit file allowlists and configured check commands, plus scoped `AGENTS.md` delivery. Example manifests live in `examples/stock_demo/`. Configured checks can execute generated code, so use trusted environments only.
- Added an instruction-policy suite with fixed edge-case grading, checkpoint resume for bundled experiments, harness fingerprints, trace-cost analysis and a managed local launcher.
- Recorded the local GGUF and server executable SHA-256 values in `model-fingerprints.json`. These identify the files on disk, not a remote endpoint.
- The latest unit suite passed 24 tests. Verification and identical-instruction control runs are in progress. A policy run and trusted-repository smoke test are queued afterward.
- Added a multi-file ReceiptKit fixture, scoped instruction reduction for trusted repositories, and exploratory task-clustered summaries. The latest suite passed 31 tests.
- Verification completed with 6/8 complete passes in each condition. The identical-instruction control passed all three pairs. The policy run has yielded tentative paired failures, including a step-limit failure. These require inspection and reproduction.
- Related work includes a November 2026 paper comparing stale, corrected and removed instructions. The project needs a narrower differentiation than comparing instruction versions alone. See `RELATED_WORK.md`.
- The policy run completed with 4/9 baseline passes and 0/9 candidate passes. The candidate changes the intended policy, so the fixed baseline grader requires human interpretation. Full traces are in `experiments/20261230-040246-7754a2e5`.
- The first trusted-repository smoke test hit the step limit in both conditions. Its traces exposed invalid edits and repeated actions. The revised adapter validates Python syntax and requires reading files before editing.
- Added optional token preflight and completion caps using the local server's template and tokenizer. A tokenizer check matched the recorded prompt token count for one existing trace. The unit suite passed 35 tests before the latest validation test.
- The prototype and documentation are saved in local Git commit `1047590`. No remote push was made. The commit uses a local automation identity.
- A multi-file trial revealed repeated invalid edits from the small model. The updated adapter checks Python syntax, supplies file contents before edits, and favors complete writes for small files. Runs from before this change remain available for comparison.
- Queued instruction-discovery comparisons, token-budget experiments, and a repeat of the multi-file fixture with the revised adapter. These run sequentially against the single local server.
- The first tool-discovery batch was stopped after 12 conditions because the model repeatedly ignored the required instruction read. The partial report is marked aborted. An explicit first-action prompt is being tested in a later pilot.
- Added an offline HTML evidence viewer. Local commits `a2223ea` and `85f648d` preserve the viewer and adapter revisions. The unit suite passed 39 tests.
- The 12,000-token policy run completed with 3/4 baseline and 2/4 candidate passes. Its reducer retained the threshold wording change for one low-stock failure. A 2,500-token run stopped both agents before finish despite passing code checks.
- The final queued checks compare repository context modes, test the explicit instruction-read prompt, and attempt to reproduce and independently validate the reduced instruction change.
- The ReceiptKit on-demand run failed all eight conditions. Preloading yielded two baseline quantity passes and two candidate failures; the duplicate task failed in both conditions. A reviewed example pair is saved under `evidence/`.
- The explicit instruction-read pilot completed with one candidate pass in two pairs. Tool use remains unreliable on this small model.
- Added an evidence exporter. The latest unit suite passed 41 tests. A repository-level instruction reduction is queued after the bundled reproduction checks.
- The bundled low-stock failure reproduced at its original seed. Neither attempted fixture reduction reproduced the same signature. The reduced instruction change produced two more paired regressions on new seeds.
- The repository reducer initially rejected the model metadata because llama.cpp changes its creation timestamp on each request. The identity comparison now ignores that timestamp while retaining model metadata checks. A fresh paired run and reducer are underway. The unit suite passed 42 tests.
- The fresh ReceiptKit quantity run passed 2/2 baseline and 0/2 candidate. The repository reducer reconfirmed the original pair, then retained only an unrelated merge-rule change in a single-seed probe. A new three-seed test is checking that finding independently.
- Held-out seeds did not confirm that attribution. Baseline passed 0/3 and the reduced candidate passed 2/3. The reducer now offers multi-seed confirmation, with a unit test. A fresh run is testing this option.
- The two-seed reducer reconfirmed the original pair at seeds 240 and 1240 and retained the negative-quantity rule change. On held-out seeds, baseline passed 1/3 and the reduced candidate passed 0/3. Two pairs failed in both conditions, so generalization remains unproven.

## End-of-session status

The local prototype, documentation, example evidence and tests are committed in the local repository. The experiments demonstrate the workflow on synthetic fixtures. They do not establish a production regression detector or a novel research result. See `EXPERIMENTS.md` and `RELATED_WORK.md` for the evidence and overlap.

## Current checks

Run `python -B -m unittest discover -v` from this directory. Set `TEMP` and `TMP` to `E:\AgentContextLab\tmp` to keep temporary files on E:.

## Next checks

- Finish and inspect the paired run, including individual grade components.
- Run a no-change control and the verification contract with the revised prompt.
- Validate the launcher and reduction helpers, and document reproducibility and limitations.
# Fixed-policy study

The study now keeps acceptance checks fixed while changing the presentation of the intended rules. It includes synthetic ReceiptFlow tasks, pinned Click and ItsDangerous source, an independent Git workspace per Codex run, and a separate Qwen calibration. See `STUDY.md` for the design and `RESULTS.md` for the completed results.

The earlier conflicting-policy experiments above remain historical smoke tests. They cannot establish a regression caused by wording alone. The first ItsDangerous encode run also exposed an ambiguity about zero bytes. The corrected v2 specification makes the expected output explicit.
