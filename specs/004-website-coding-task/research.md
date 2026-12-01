# Research — Website coding task

## Working copies

- **Decision** Make a base copy once per pinned commit with `git clone` from the owner's checkout into a harness-owned folder, check out the commit, and run `npm ci` as an operator step. For each run, copy the tracked files into a fresh working copy and link its `node_modules` to the base copy's.
- **Rationale** Cloning reads the owner's repository without changing it. `git worktree add` would write into the owner's `.git` folder, which spec 004 forbids. Installing dependencies once avoids network access during runs (FR-004). Linking `node_modules` avoids copying about a hundred thousand files per run.
- **Safeguard** Before each run, compare the base copy's `package-lock.json` hash and a `node_modules` file count with values recorded at preparation. Refuse the run on a mismatch.
- **Owner checkout check** Record `git status --porcelain` and the HEAD commit of the owner's checkout before and after each run. Any difference fails the run.

## Network

- **Decision** Run Jest through a harness-owned configuration that extends the repository's `jest.config.js` and adds a setup file. The setup file makes `http`, `https`, `net`, and the global `fetch` throw on use. Tests are expected to replace `fetch` with a mock, as the repository's existing store tests do.
- **Rationale** The only code that runs is the fixed Jest command, so the network guard needs to cover what Jest executes. The agent cannot run arbitrary commands.
- **Limit** This is not operating-system isolation. A test could still reach the network through a module the guard does not patch. The trace records the guard version, and a later spec can add OS-level isolation.

## First task

- **Text given to the agent** Add a Jest test file for the Books store at `remotes/books/tests/useBookStore.test.js` covering `loadBooks`: the request it sends, and what it stores for a 204 response, an error status, a successful response, and a failed request. Run the tests before answering.
- **Readable files** `remotes/books/store/useBookStore.js`, `remotes/books/index.js`, `remotes/home/tests/useImageStore.test.js` as an example of this repository's store tests, `jest.config.js`, `jest.setup.js`, and `ui-kit/src/hooks/useEnv.js`.
- **Writable files** Only `remotes/books/tests/useBookStore.test.js`, which does not exist at the pinned commit.

## Grading

- **Decision** The grader runs the agent's test file against the real store and against hidden mutants of `useBookStore.js`. The agent's test must pass on the real store and fail on each mutant.
- **Mutants**
  1. Request path changed from `/books` to `/book`.
  2. `credentials: "include"` removed.
  3. The 204 branch no longer sets `empty`.
  4. The error-status branch no longer sets `error`.
  5. The success branch keeps the old `currentIndex`.
  6. The catch branch no longer sets `error`.
- **Pass** The test passes on the real store, fails on every mutant, and the repository's existing tests still pass. Report the number of mutants caught as a secondary score.
- **Rationale** A test that always passes, or that checks nothing, cannot fail on a mutant. Mutants catch a weak test without the grader judging the test's wording. The agent never sees them, so it cannot write a test aimed only at them.

## Tools

- **Decision** Three new tools besides reading: `read_file` over the readable files in the working copy, `write_file` for the one allowlisted path with a size cap, and `run_tests` with no arguments, which runs Jest on the Books tests folder.
- **Rationale** A whole-file write is simple to check and suits one new file. Line-range edits wait for a task that changes existing code.

## Model settings

- **Decision** Start with the spec 003 model settings: Qwen3 8B, thinking off, greedy, seed 42, 4096-token context.
- **Open risk** A whole test file plus the read files may not fit in 4096 tokens. If the first live run hits context or generation limits, raise the context to 8192 as a recorded condition.
