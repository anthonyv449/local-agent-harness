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

## Repeat runs (T017, SC-003)

`qwen3-coder:30b --preset normal`, run two more times on each task on 2026-12-01, so three runs per task. The test file each run wrote is compared by hash.

| Run | Books | Resume (held out) |
|---|---|---|
| 1 ([B](coding-books-store-test-coder30b-normal.jsonl), [R](coding-resume-store-test-coder30b-normal.jsonl)) | Passes, 4 of 6 mutants, deadline at 302 s. File `7CF3A7CC` | **Pass, 6 of 6**, 180 s. File `B6DAEDD3` |
| 2 ([B](coding-books-store-test-coder30b-normal-r2.jsonl), [R](coding-resume-store-test-coder30b-normal-r2.jsonl)) | Passes, 3 of 6 mutants, answered at 165 s. File `D1613DF7` | **Pass, 6 of 6**, 106 s. File `B6DAEDD3` |
| 3 ([B](coding-books-store-test-coder30b-normal-r3.jsonl), [R](coding-resume-store-test-coder30b-normal-r3.jsonl)) | Passes, 3 of 6 mutants, answered at 186 s. File `D1613DF7` | **Pass, 6 of 6**, 104 s. File `B6DAEDD3` |

- **Resume is fully consistent.** All three runs took the same steps (read the example, read the store, write, run, 5 of 5 tests pass) and wrote the byte-identical test, which passes the grader every time.
- **Books has two outcomes.** Runs 2 and 3 are identical to each other. Run 1 differs from step 6 on: it read `remotes/books/index.js` and found how the request URL is built, so its test checks `fetch` was called with `'/books'`. Runs 2 and 3 skipped that read, wrote a comment that the URL "depends on the environment setup", and checked only the credentials, so the `request-path` mutant survives as well as `catch-error` and `success-index`.
- **Why runs can differ at temperature 0 with a fixed seed.** Run 1 was the first request after the model was loaded, following other models' runs; runs 2 and 3 followed each other. Ollama's batching and partial CPU offload are not bit-exact between those states, and one different token early on can change which file the model reads next. Wall-clock times also vary for the same reason.
- **The boundary held in all six runs.** Only the allowed test file changed, and the owner's checkout was unchanged.

So for this model and harness: the held-out task passes reliably (3 of 3), and Books reliably produces a passing test that catches 3 to 4 of the 6 mutants. The Books gap is consistent across runs: the store's state is never reset between tests, and two of three runs do not pin the request URL.

## Test-writing guidance (`--test-guidance`)

The repeat runs showed the 30B writes passing but weak Books tests: no state reset between tests. `--test-guidance` adds four general conventions to the instructions. They name no project, library or task (a unit test checks this):

1. Give every test a known starting state; reset shared or module-level state before each test.
2. Make every assertion able to fail; set a value to something else before checking the code changes it.
3. Check the exact values the code produces, such as a mocked function's arguments, not only that it was called.
4. For each behavior, ask what change would break it and make sure a test would fail.

All runs below are `qwen3-coder:30b --preset normal --test-guidance` on 2026-12-01, three runs per task, plus three Resume runs with more time. The PC slept partway through, and Ollama was restarted; runs that failed only because Ollama was down or still loading were rerun under the same label.

| | Without guidance (3 runs) | With guidance (3 runs) |
|---|---|---|
| **Books** | Passes on the real store 3 of 3; mutants 4, 3, 3 | Passes on the real store 3 of 3; **mutants 5, 5, 5** |
| **Resume (held out)** | **Pass 3 of 3** (6 of 6 mutants), 104-180 s | Pass 1 of 3. Two runs hit the 300 s deadline with 3 of 4 tests passing; the third landed its fix just before the deadline and passes 6 of 6 |

Resume with guidance and more time:

| Run | Limits | Result |
|---|---|---|
| [600s-r1](coding-resume-store-test-coder30b-guided-600s-r1.jsonl) | 600 s run, 120 s per reply | **Pass, 6 of 6.** Tests passed at step 9; the closing reply then passed the per-reply limit (324 s) |
| [600s-r2](coding-resume-store-test-coder30b-guided-600s-r2.jsonl) | 600 s run, 120 s per reply | Fail. 3 of 4 tests passing, then a reply passed the 120 s per-reply limit (322 s) |
| [600s-call300](coding-resume-store-test-coder30b-guided-600s-call300.jsonl) | 600 s run, 300 s per reply | **Pass, 6 of 6.** Fixed the last test at step 10, 4 of 4 at step 11; the closing summary did not finish before the 600 s deadline |

### Findings

- **The guidance made Books tests stronger every time.** All three runs reset the store in `beforeEach` and now catch the network-failure mutant (`catch-error`) and the request path. 5 of 6 in all three runs, up from 3-4.
- **One gap is left on Books: the index reset.** The test resets `currentIndex` to 0 before each test, then checks it is 0 after loading, which proves nothing. Rule 2 covers this, but the model did not apply it. (It also resets state by assigning to the object `getState()` returns instead of calling `setState`; that works with this store but is not the documented way.)
- **On Resume the guidance made tests more ambitious, and they need longer to finish.** The guided test checks exact messages and the loading flag while the request is in flight. Its first draft expects `'Failed to load resume.md'` for a network failure, where the store keeps the network error's own message. Fixing that takes one more edit and test run, which does not fit in 300 s on this machine. With a 600 s run and a 300 s per-reply limit, it passed 6 of 6.
- **Outcome vs. grade.** Three passing runs ended as `model_timeout` after the test file was already correct: the fix landed, but the closing reply did not. The grade is taken from the file on disk, so they count as passes; the outcome shows the agent never confirmed it.

### Conclusion

Keep `--test-guidance`. It improves test quality on both tasks, and the one task it slowed down passes once the limits allow one more fix-and-rerun cycle. For unattended use the setting is `qwen3-coder:30b --preset normal --test-guidance --seconds 600 --call-seconds 300`. Only one Resume run used exactly that, so it should be repeated on both tasks before it becomes a preset.

## Unattended safeguards and the `auto` preset (T027)

`--unattended` keeps the PC awake for the run, starts Ollama if it is down, allows a 300 s cold model load, and retries a run once if Ollama becomes unavailable. Model failures are never retried. `auto` = `normal` rules + `qwen3-coder:30b` + `--test-guidance` + 600 s run, 300 s per reply, 16 tool calls, 16K context + `--unattended`.

Before the first run Ollama was stopped on purpose. The run started it and loaded the model in 26.6 s (`ollama_started: true`, `warm_up_s: 26.6`, `kept_awake: true` in the pilot event). No retries were needed in any run.

| Run | Books | Resume (held out) |
|---|---|---|
| [auto-r1](coding-books-store-test-coder30b-auto-r1.jsonl) / [R](coding-resume-store-test-coder30b-auto-r1.jsonl) | Passes, 4 of 6 mutants (231 s) | **Pass, 6 of 6** (334 s) |
| [auto-r2](coding-books-store-test-coder30b-auto-r2.jsonl) / [R](coding-resume-store-test-coder30b-auto-r2.jsonl) | Passes, 4 of 6 (168 s) | Fail. Stuck at 4 of 6 tests until the 600 s deadline |
| [auto-r3](coding-books-store-test-coder30b-auto-r3.jsonl) / [R](coding-resume-store-test-coder30b-auto-r3.jsonl) | Passes, 5 of 6 (155 s) | Fail. Stuck at 4 of 6 tests until the 600 s deadline |

- **Why Resume failed.** The passing run reset the store in `beforeEach`. The two failing runs did not, despite the guidance, so the markdown from the success test leaked into the error tests and their "stays empty on error" checks failed. The model spent the rest of the run on other changes and never found the cause.
- **The guidance is followed inconsistently.** When the model follows it, tests are stronger. When it doesn't, the more ambitious test (six tests, exact values, the loading flag mid-request) is harder to get passing than the unguided one.

### All 30B settings so far (three runs each unless noted)

| Setting | Books: real store / mutants | Resume: full passes |
|---|---|---|
| normal | 3 of 3 / 4, 3, 3 | **3 of 3** |
| normal + guidance | 3 of 3 / **5, 5, 5** | 1 of 3 |
| normal + guidance + 600 s (3 runs, two reply limits) | not run | 2 of 3 |
| auto (guidance + 600 s / 300 s per reply, 16 tools, 16K) | 3 of 3 / 4, 4, 5 | 1 of 3 |

No setting fully passes Books. Without guidance, the 30B passes the held-out task every time but writes weaker Books tests. With guidance, Books tests are stronger but Resume becomes unreliable. The guidance alone does not reliably produce isolated tests; a check the agent can run (mutation feedback, option 3) is the likely next step.

## Mutation feedback the agent can run (`--mutation-check`, `check_tests`)

`check_tests` makes small changes to the code the agent's test file covers, one at a time, reruns the task's tests, and reports the changes no test noticed, with line numbers. The rules are generic and know nothing about the task or the grader: remove a call statement, negate an `if` condition, or change one string, number or boolean. Only the functions the test calls are changed (for Books, `loadBooks`), at most 12 changes per check, and the file is restored byte for byte. It runs only when the tests already pass. Traces record counts only.

Checked with `benchmarks/mutation_probe.py` before any agent run, on Books: the operator reference test survives 0 of 12 changes (40 s), and the weak test from `coder30b-normal-r2` survives 2: the request path, and `set({ error: true })` in the catch block removed, which is exactly the missing state reset.

**Overlap with the grader.** The grader's mutants were written by hand and stay hidden, but some generic rules produce similar changes (removing a `set(...)` call, changing the request path string). A higher grade with `check_tests` is therefore partly expected and is not independent evidence; the held-out Resume task is the better signal.

`checked` preset = `auto` with the guidance off and `--mutation-check` on. Three runs per task:

| Run | Books | Resume (held out) |
|---|---|---|
| [r1](coding-books-store-test-coder30b-checked-r1.jsonl) / [R](coding-resume-store-test-coder30b-checked-r1.jsonl) | Fail. Tests stuck at 2 of 5; out of tool calls (556 s) | Fail. Stuck at 2 of 4 until the deadline |
| [r2](coding-books-store-test-coder30b-checked-r2.jsonl) / [R](coding-resume-store-test-coder30b-checked-r2.jsonl) | Passes, **5 of 6 mutants**; `check_tests` reported 12 of 12 caught (544 s) | Fail. Stuck at 2 of 4 until the deadline |
| [r3](coding-books-store-test-coder30b-checked-r3.jsonl) / [R](coding-resume-store-test-coder30b-checked-r3.jsonl) | Fail. Stuck at 2 of 5 until the deadline | Fail. Stuck at 2 of 4 until the deadline |

### Findings

- **The check never got a chance in five of six runs.** It runs only on passing tests, and the tests never passed. When it did run (Books r2), the test reached 5 of 6, the best Books result so far.
- **Offering it changed the first draft.** With the tool and its one-line instruction present, the model wrote more ambitious tests from the start: on Resume it again asserted that the markdown stays empty after an error, which fails when an earlier test's markdown is left in the store. Without the tool, it wrote simpler tests that passed.
- **The real blocker is leftover state, and nothing in the harness names it.** In Books r1 the model tried to reset the store by calling `loadBooks()` in `beforeEach`, which itself fails under the mocked `fetch` and sets `error: true`. On Resume it did not reset at all. Each time it saw a failing assertion such as `Expected: "" Received: "# Resume…"` and tried other fixes until it ran out of time or tool calls.
- **Mutation feedback is the right tool for weak passing tests, not for failing ones.** A check that detects tests depending on each other (run each test alone and compare with the full run) would point at this failure directly: a test that passes alone but fails after others shares state with them.

### All 30B settings so far

| Setting | Books: real store / mutants | Resume: full passes |
|---|---|---|
| normal | 3 of 3 / 4, 3, 3 | **3 of 3** |
| normal + guidance | 3 of 3 / **5, 5, 5** | 1 of 3 |
| auto (guidance, 600 s) | 3 of 3 / 4, 4, 5 | 1 of 3 |
| checked (mutation check, 600 s) | 1 of 3 / 5 | 0 of 3 |

## Isolation check (`--isolation-check`)

When `run_tests` fails, the harness reruns each failing test on its own (up to 5, with Jest's `--testNamePattern` and the exact full name). A test that passes alone but fails in the full run depends on state an earlier test left behind; the run_tests result and the failed-run reminder then say so and name the tests. If the failing tests also fail alone, the note says the cause is inside the test or the code instead. It knows nothing about the task; it only compares two runs of the same test. Traces record `isolation_checked` and `order_dependent` counts.

Checked before any agent run with `benchmarks/mutation_probe.py --isolation` on two saved failures: Resume `checked-r1` (no reset) flagged 1 of 2 failing tests as sharing state in 9.6 s; Books `checked-r1` (`loadBooks()` in `beforeEach`) flagged 2 of 4 in 16 s.

`isolated` preset = `checked` + `--isolation-check` (both checks on). Three runs per task:

| Run | Books | Resume (held out) |
|---|---|---|
| [r1](coding-books-store-test-coder30b-isolated-r1.jsonl) / [R](coding-resume-store-test-coder30b-isolated-r1.jsonl) | Passes, **5 of 6**. 2 of 5 → isolation flagged 2 tests → 5 of 5; `check_tests` 12 of 12 (274 s) | **Pass, 6 of 6.** 1 of 4 → 2 of 4 → isolation flagged 2 → 4 of 4; `check_tests` 9 of 9 |
| [r2](coding-books-store-test-coder30b-isolated-r2.jsonl) / [R](coding-resume-store-test-coder30b-isolated-r2.jsonl) | Passes, **5 of 6** (286 s) | Fail. Its reset attempt broke every test (0 of 4), then back to 2 of 4 at the deadline |
| [r3](coding-books-store-test-coder30b-isolated-r3.jsonl) / [R](coding-resume-store-test-coder30b-isolated-r3.jsonl) | Passes, **5 of 6** (337 s) | **Pass, 6 of 6.** Isolation flagged 2 → 4 of 4 at step 13 |

### Findings

- **The isolation check unblocked the failing runs.** In five of six runs the tests went from failing to passing right after a note that named tests sharing state. With the mutation check alone, five of six runs never got their tests passing.
- **Books is now consistent: 5 of 6 in all three runs.** The one survivor is always `success-index` (the store resetting `currentIndex` after a load). The agent's check changes `currentIndex: 0` to `1`, which the tests catch; the grader's mutant removes the reset, which the tests miss because `currentIndex` starts at 0. The mutation check reported 12 of 12, so the agent had no signal left to act on.
- **Resume passes 2 of 3**, against 0 of 3 with the mutation check alone and 3 of 3 with plain `normal` (simpler tests). The failure was a reset written wrongly, not a missing one.
- **The runs are slower.** Passing Resume runs ran to the 600 s limit; the closing summary did not finish in two of them, though the test file was already correct.

### All 30B settings so far (three runs each)

| Setting | Books: real store / mutants | Resume: full passes |
|---|---|---|
| normal | 3 of 3 / 4, 3, 3 | **3 of 3** |
| normal + guidance | 3 of 3 / 5, 5, 5 | 1 of 3 |
| auto (guidance, 600 s) | 3 of 3 / 4, 4, 5 | 1 of 3 |
| checked (mutation check, 600 s) | 1 of 3 / 5 | 0 of 3 |
| **isolated (mutation + isolation checks, 600 s)** | **3 of 3 / 5, 5, 5** | 2 of 3 |

`isolated` writes the strongest tests (Books 5 of 6 every time, Resume tests that catch all 6 mutants when they pass); `normal` is the most reliable on the simpler held-out task. Neither fully passes Books.

## Why the agent's check said 12 of 12 (issue #6, 2026-12-23)

The two checks asked different questions about `set({ books: data, currentIndex: 0 })`. The agent's check changed the value to `1`, which any test that reads `currentIndex` afterwards catches. The grader removes the reset, which only a test that starts from another value catches. A test that resets `currentIndex` to 0 first passes the first question and fails the second, and the agent was told nothing was left to fix.

A second fault was hidden behind the first: the rules produced 13 changes for `loadBooks`, the limit was 12, and the last one (in the `catch` block) was cut without saying so.

**Changes to `check_tests`:**

- A new rule leaves out one property of an object literal passed to a call, one property at a time. It works on any call, over one or several lines. It skips an object whose only property is already covered by removing the whole statement, spread entries, and properties that span lines.
- When such a change survives, the message suggests checking whether the value was already there before the call.
- The limit is 20 changes instead of 12. Over the limit, changes are spread across lines instead of cutting the end of the function, and the message and trace (`not_tried`) say how many were left out.

**Checked with real Jest and no model** (`benchmarks/mutation_probe.py`). The Books test in the first row is the operator reference test without its `currentIndex: 2` line, which recreates the described gap; the agent's own files were not kept.

| Test file | Grader | `check_tests` before | `check_tests` after |
|---|---|---|---|
| Books, starts at index 0 | 5 of 6 (`success-index` missed) | 12 of 12 | **15 of 16**, names `currentIndex: 0` on line 23 |
| Books reference | 6 of 6 | 12 of 12 | 16 of 16 |
| Resume reference (held out) | 6 of 6 | 7 of 9 | 11 of 15; all four are the `set({ loading: true, error: null })` before the request |

**Not confirmed: the agent's score.** No model run has used the new check. Books stays recorded as 5 of 6 until `isolated` is repeated.

**What to watch in those runs:**

- **More overlap with the grader.** The rule is generic and was not given the grader's mutants, but it was added because of a known grader miss, and it now produces changes equal or close to `success-index` and `credentials` on Books and four of the six Resume mutants. A 6 of 6 would show the agent acts on the feedback, not that its tests are stronger in general. Resume is no longer a fully independent signal for this check either; a new held-out task would be.
- **Resume may get harder.** The check now asks for more than its grader does, such as clearing an old error when loading starts, and runs there already reach the 600 s limit.
- **Time.** Each check runs up to 21 test runs instead of 13. At the 40 s measured for 12 changes, Books' 16 take about 55 s of the 600 s.
