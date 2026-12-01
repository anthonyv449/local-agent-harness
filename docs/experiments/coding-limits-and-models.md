# Coding tasks: longer limits vs. a larger model (spec 004)

Date: 2026-11-30. Question: for unattended local use, does giving the model more room help more than a bigger model? Both coding tasks were run under two sets of limits with two models. Every run uses the general harness rules from runs 9-11 (text edits, missing-module hint, read what you import, edit limit), and the boundary held in every run: only the allowed test file changed and the owner's checkout was unchanged.

## Setup

| Preset | Run time | Per reply | Tool calls | Context | Reply cap |
|---|---|---|---|---|---|
| `normal` (run 11's setting) | 300 s | 120 s | 12 | 8,192 | 2,048 |
| `patient` | 1,800 s | 300 s | 30 | 16,384 | 4,096 |

| Model | Size | Notes |
|---|---|---|
| `qwen3:8b` (thinking off) | 5.2 GB | At 16K context Ollama split it about 15% CPU / 85% GPU on the RX 6600. |
| `qwen3-coder:30b` | 18 GB | Coding-tuned mixture of experts, 30.5B total, 3.3B active per token, no thinking. Approved by digest `06c1097e…`. Mostly runs from system RAM. |

Run with `benchmarks/run_matrix.ps1 -Model <model> -Preset <preset> -Label <label>`.

## Results

| | Books | Resume (held out) |
|---|---|---|
| **8B, normal** ([11](coding-books-store-test-11.jsonl), [1](coding-resume-store-test-1.jsonl)) | Fail. 3 of 4 tests passing at the 300 s deadline | Fail. 0 of 4, stopped on repeated no-op edits (75 s) |
| **8B, patient** ([B](coding-books-store-test-8b-patient.jsonl), [R](coding-resume-store-test-8b-patient.jsonl)) | Fail. 1 of 4, the model answered at 632 s | Fail. First reply was 939 tokens with no tool call, then a reply passed 4,096 tokens (250 s). No file written |
| **30B coder, normal** ([B](coding-books-store-test-coder30b-normal.jsonl), [R](coding-resume-store-test-coder30b-normal.jsonl)) | Test passes on the real store, **4 of 6 mutants**. Hit the deadline (302 s) just after the tests went green | **Pass. 6 of 6 mutants** (180 s) |
| **30B coder, patient** ([B](coding-books-store-test-coder30b-patient.jsonl), [R](coding-resume-store-test-coder30b-patient.jsonl)) | Test passes, **4 of 6 mutants** (349 s) | Test passes, **5 of 6 mutants** (954 s) |

A first 8B patient pair with a 2,048-token reply cap is kept as `*-8b-patient-cap2048.jsonl`: Books gave up at 499 s with the suite not loading, and Resume stopped when a reply passed 2,048 tokens. The cap was then raised to 4,096 for all patient runs.

## Findings

- **The model matters far more than the limits.** The 30B coder wrote a passing test on both tasks under both limits. The 8B never did. The difference shows from the first step: the 30B read the store under test before writing (on Books it read the store, the example and `jest.setup.js` first), while the 8B wrote first and guessed.
- **More room did not help the 8B.** It did not run out of time; it gave up or got stuck. With the patient limits it answered with failing tests, sent no-op edits, or replied at length without calling the write tool (traces keep sizes, not text, so what those replies said is not recorded).
- **More room did not help the 30B either.** Books came out the same (4 of 6), just finishing cleanly instead of at the deadline. On Resume the patient run took five times as long and caught one fewer mutant (it missed the request path). Each cell is one run, and a different context size changes even greedy output, so this is not evidence that the longer limits hurt.
- **What the 30B's Books test misses.** It never resets the store between tests. `error` stays `true` from the error-status test, so the network-failure test passes even when the store's catch block is removed; `currentIndex` is already 0, so the index reset is not checked. Those are the two surviving mutants (`catch-error`, `success-index`). The grader is catching a real test-quality gap, not a technicality.
- **Speed.** The 30B was not slow despite living mostly in RAM: three of its four runs took 180-350 s, comparable to the 8B. The patient Resume run took 954 s.

## Conclusion

For unattended local coding on this machine, use `qwen3-coder:30b` with the `normal` limits. It passed the held-out task outright and produced a passing, mostly mutant-catching test on Books, in three to five minutes. Longer limits are a safety margin, not a quality lever. The remaining Books gap (test isolation) is the next thing to look at, and a repeat of each 30B run would show how stable these results are (SC-003).
