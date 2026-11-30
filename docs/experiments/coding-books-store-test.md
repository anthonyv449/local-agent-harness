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

## Next comparisons

- Name the example in the task: follow `remotes/home/tests/useImageStore.test.js` and use Jest.
- Keep the 8192-token context for coding tasks, recorded as part of the condition.
- Allow a second failed-run reminder, or include the test output's first error line in the reminder.

All offline tests pass. Run 1's and run 3's working copies were kept for review.
