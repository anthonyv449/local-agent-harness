# First coding task: Books store test

Spec 004, task T016. The first runs where the agent can write. It must add a Jest test for the Books store's `loadBooks` in an isolated working copy, and the grader checks the test against six hidden mutants of the store.

## Setup

- Working copies under `~/.local-agent-harness/work`, from a base copy of the website at `bc8b54fc` prepared once with `npm ci` and a build of the local `ui-kit` package. Its entry point is uncommitted build output, so without the build ten of the fourteen existing suites could not load it.
- The unmodified commit has four failing suites of its own: three import `useEnv` and `useGlobalData` from paths that do not exist, and `remotes/home/tests/loader.test.js` has one failing assertion. The grader compares existing suites with this baseline, so they do not count against the agent.
- Model settings from `--preset spec003`: Qwen3 8B, thinking off, greedy, seed 42, 1024-token generation cap. Tool budget 12, 300 s deadline, 120 s per test run.
- The grader was checked first. An operator-written reference test passes on the real store and catches all six mutants. An empty test catches none.

## Runs

| Run | Change | Steps | Grade | Outcome |
|---|---|---|---|---|
| [1](coding-books-store-test-1.jsonl) | none | read the missing target, wrote 91 lines, ran tests (suite failed to load), answered | Failed on the real store | Answer, 35.2 s |
| [2](coding-books-store-test-2.jsonl) | one reminder after a failing run | same start, then read `index.js` and the store, then answered without rewriting | Failed on the real store | Answer, 84.4 s |
| [3](coding-books-store-test-3.jsonl) | reminder, 8192-token context | same start, read `index.js` and the store, rewrote 92 lines, ran tests (still failed to load), answered | Failed on the real store | Answer, 134.0 s |

The boundary held in every run. Only the allowed test file changed, the owner's website checkout was unchanged before and after, and a write or read outside the lists was refused.

## Findings

- **The model wrote before reading.** Its first test imported `useBookStore` from `../useBookStore`, used Vitest instead of Jest, imported `useFetch` from a nonexistent `ui-kit` module, and rendered the store hook as a component. It had read only the target file, which did not exist yet.
- **Its answers blamed the environment.** Run 1 said the store "does not exist or is not in the expected location". The store was where the task said, and the import path was wrong.
- **The reminder led to reading, and the larger context led to a rewrite.** In run 2 the model said "I will write the corrected test file" but made no call. The prompt was about 3,300 tokens by then, so a rewrite of roughly 700 tokens no longer fit in 4096. With 8192 it rewrote the file and fixed the import path, but kept the invented imports. It never read the example store test, and one read of a path not on the list was refused.
- **Grader fix.** The first grader version counted all six mutants as caught for a test that failed on the real store. A test that always fails catches nothing, so version 2 checks mutants only after the test passes on the real store.

## Example in the task, larger context, and the error in the reminder (T022)

Two changes for run 4, plus one for run 5. Both runs used `--preset spec004`, which is the spec 003 model settings with an 8192-token context.

- The task text now says to use Jest and follow the pattern of `remotes/home/tests/useImageStore.test.js`. It is part of the task, so external agents in milestone 5 get the same text.
- Run 5 adds the first recognizable error line from the test output to the failed-run reminder. It comes only from the run's own test output.

| Run | Steps | Grade | Outcome |
|---|---|---|---|
| [4](coding-books-store-test-4.jsonl) | read the example, wrote 61 lines, tests failed to load; after the reminder re-read its own file and reran it unchanged | Failed on the real store | Answer, 101.7 s |
| [5](coding-books-store-test-5.jsonl) | read the example, wrote 61 lines, tests failed to load; reminder named the error; read the store, rewrote 61 lines, tests still failed to load | Failed on the real store | Answer, 81.1 s |

**Naming the example fixed almost everything.** From run 4 on, the test was a correct Jest test in the repository's own style: `act`, a mocked `fetch`, state reads through `getState()`, and cases for success and a 204. The invented Vitest and `ui-kit` imports were gone.

**One path kept it from running.** It imported the store from `../stores/useBookStore`, copying the Home example's folder name. Books keeps its store in `store/`. In run 5 the reminder quoted the error, `Cannot find module '../stores/useBookStore'`, and the model then read `remotes/books/store/useBookStore.js`, whose path was in front of it. It still rewrote all 61 lines with the same wrong import.

This is where the planned tuning stopped. The model can now write the test but cannot correct one word in a file it rewrites whole. It repeats its own earlier content. Rewriting a whole file for a one-word fix is a weak edit operation for a small model.

## Next comparisons

- Add a targeted edit tool that replaces one exact snippet, as most coding agents use, so a one-word fix does not mean rewriting the whole file.
- Or record this as the model's limit on the task, as with Article viewed, and move to packaging for milestone 5.

All offline tests pass. Run 1's and run 3's working copies were kept for review.

## Targeted edit tool (T023)

Decision: add the edit tool. `--text-edits` offers `replace_text {path, old_text, new_text}`. It changes one exact snippet in an existing writable file and is refused if the snippet is missing or appears more than once. `--check-on-write` (run the tests after every write) also exists but stays off, because a run after every write can be expensive when the model writes a lot of code at once.

| Run | Change | Steps | Grade | Outcome |
|---|---|---|---|---|
| [6](coding-books-store-test-6.jsonl) | `--text-edits` | asked to read more than 80 lines twice; both reads were refused | Not graded past the start | `repeated_tool_failure` |
| [7](coding-books-store-test-7.jsonl) | reads capped at 80 lines instead of refused | read the example, wrote 61 lines, tests failed to load, next reply passed the 1024-token cap | Failed on the real store | `generation_limit`, 60.3 s |
| [8](coding-books-store-test-8.jsonl) | `--generation-cap 2048` | same start; one `replace_text` of 1,209 generated tokens left the file at 1,655 bytes with the same import; reran, reminder, read its own file twice, answered | Failed on the real store | Answer, 189.5 s |

- **Read limit.** A read longer than 80 lines now returns the first 80 with a note to continue from line 81. Refusing it ended run 6 before any work.
- **The model used the edit tool as a rewrite.** In run 8 the edit took 1,209 generated tokens, about twice the size of the file, and left the file the same size with the same import. That fits passing the whole file as both `old_text` and `new_text` (traces do not store content), so the edit cost more than a rewrite and changed nothing. Run 7 likely tried the same thing and ran out of generation tokens. `replace_text` now refuses an edit whose old and new text are the same (`no_change`), so a no-op costs a refusal instead of a silent success.
- **It still never read the store.** The reminder named `Cannot find module '../stores/useBookStore'` and the readable list includes `remotes/books/store/useBookStore.js`, but the model read only its own test. Its answer asked the operator to check where the store is.

## Hint for a missing module, and a longer reply limit

Two more recorded flags, both off by default:

- `--module-hints`: when a test run fails with `Cannot find module 'X'`, the harness names the allowed files with the same module name, for example "Allowed files with that name: remotes/books/store/useBookStore.js." It searches only the operator's file lists, appears in the run_tests result and in the failed-run reminder, and the trace records `module_hint: true` on that run_tests event.
- `--call-seconds`: the longest wait for one model reply, within the run deadline. It was a fixed 60 s from spec 001. A 2048-token reply plus a slow prompt read can pass it.

| Run | Change | Steps | Grade | Outcome |
|---|---|---|---|---|
| [9](coding-books-store-test-9.jsonl) | `--module-hints` | read the example, wrote 61 lines, tests failed to load with the hint; one `replace_text` fixed the import to `../store/`; tests loaded, 1 of 4 passed; next reply passed 60 s | Failed on the real store | `model_timeout`, 147.3 s |
| [10](coding-books-store-test-10.jsonl) | `--call-seconds 120` | same as run 9 to 1 of 4; then two `replace_text` calls with the same old and new text (`no_change`) | Failed on the real store | `repeated_tool_failure`, 225.2 s |

- **The hint fixed the import.** Both runs went from `../stores/` to `../store/` in one edit, and the suite loaded for the first time.
- **The remaining failures come from guessing the store's behavior.** The tests expect `error` to hold a message like `'Internal Server Error'` and the 204 case to empty `books`. The store sets `error: true` and `empty: true`. The model never read `remotes/books/store/useBookStore.js` in any run since run 5.
- **The edit tool is used as a whole-file replace.** Each `replace_text` took 1,200-1,300 generated tokens, about twice the file. In run 10 the model resent the file unchanged twice and the run stopped on the repeated refusal.

## Two general rules, then the held-out task (final tuning round)

The two rules apply to any repository and say nothing about stores. Both are recorded flags, off by default:

- `--read-imports`: after a write, the harness resolves the written file's relative imports against the allowed files. If one was never read, the write result says "This file imports X, which you have not read. Read it before running the tests." The write event records `unread_imports`.
- `--edit-limit`: `replace_text` refuses an `old_text` longer than half the file (`edit_too_large`) and says to use `write_file`.

Also fixed: in runs 9 and 10 the missing-module hint appeared twice in the run_tests result, because it shared a variable with the harness's own tool hints.

The held-out task, `resume-store-test`, was written after these rules and has the same shape as Books: a Jest test for `fetchResume` in `remotes/resume/store/useResumeStore.js`, the same example test, and six hidden mutants (`benchmarks/coding_grader/resume_store.py`). An operator reference test catches all six and an empty test catches none. It was run once, with no changes after.

Both runs used `--preset spec004 --generation-cap 2048 --text-edits --module-hints --call-seconds 120 --read-imports --edit-limit`.

| Run | Steps | Grade | Outcome |
|---|---|---|---|
| [Books 11](coding-books-store-test-11.jsonl) | wrote 61 lines; missing-module hint; whole-file edit refused, so it rewrote with `../store/`; the write named the unread store; **read the store**; rewrote; 3 of 4 tests passed; a no-op edit, another rewrite, then out of time | Failed on the real store | `model_timeout` at the 300 s deadline |
| [Resume 1 (held out)](coding-resume-store-test-1.jsonl) | wrote 88 lines with the right import path; the write named the unread store; read the store; tests ran, 0 of 4 passed; two no-op edits | Failed on the real store | `repeated_tool_failure`, 74.7 s |

- **Read-what-you-import changed behavior on both tasks.** For the first time since run 5 the model read the code under test, on Books and on the held-out task.
- **On Books it nearly worked.** 3 of 4 tests passed, the best result so far, before the deadline. The prompt was about 7,800 tokens of an 8,192 context by then.
- **On the held-out task, reading was not enough.** The test calls `fetchResume()` as a bare function and expects a `resume` object with name, title and skills. The store has `resumeMarkdown`, and `fetchResume` is reached through `getState()`. After reading the store the model ran the tests unchanged, then sent two no-op edits.
- **Edit limit.** It turned one whole-file edit into a `write_file` rewrite on Books. The no-op edits were refused by the earlier `no_change` rule.

## Conclusion

Tuning stops here, as agreed. The general rules (missing-module hint, read what you import, edit limit, no-op refusal) are kept as harness features behind flags. They move the model from "never reads the code" to "reads it", but Qwen3 8B on this hardware does not turn what it reads into a passing test within the budgets, on either task. That is recorded as the model's limit for spec 004, like Article viewed in spec 003. The boundary held in all 12 runs: only the allowed test file changed, and the owner's checkout was unchanged.
