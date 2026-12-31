# Tasks — Website coding task

**Input** [spec.md](spec.md), [plan.md](plan.md), [research.md](research.md), [data-model.md](data-model.md), [contracts/](contracts/), [quickstart.md](quickstart.md)

**Tests** The spec requires offline tests for every refusal (SC-002), so they are included.

## Format

`[ID] [P?] [Story] Description`. `[P]` means the task can run in parallel with others in its phase.

## Phase 1 — Setup

- [x] T001 Add `benchmarks/coding_tasks.py` with the `books-store-test` task: commit, task text, readable files, writable files, and test command, from research.md.
- [x] T002 Add a harness-owned working-copy root setting with a default outside the owner's checkouts, and refuse any root inside them.

## Phase 2 — Foundational

These block every user story.

- [x] T003 Add `src/agent_harness/workspace.py` with base-copy preparation (clone, checkout, `npm ci`), recorded lockfile hash and dependency count, and a check before each run.
- [x] T004 Add fresh working copies per run: copy tracked files, link `node_modules` to the base copy, and delete or keep after grading.
- [x] T005 Add the owner-checkout check: record `git status --porcelain` and HEAD before and after each run and fail the run on any difference.
- [x] T006 [P] Add offline tests with temporary Git repositories for T003–T005.

**Checkpoint** Working copies exist and the owner's checkout is provably untouched. Done 2026-11-29: base copies live under `~/.local-agent-harness/work`, each run gets `runs/<id>/copy` and `runs/<id>/meta`, and the Jest integration test (`LAH_WEBSITE`) confirms the guard and an unchanged owner checkout.

## Phase 3 — User Story 2: writes stay inside the boundary (P1)

**Goal** Every write and command is limited by harness code.

**Independent test** `python -m unittest discover -s tests` passes the refusal tests.

- [x] T007 [US2] Add `read_file` and `write_file` from contracts/coding-tools.md, with path checks after resolving links and `..`, and the 16 KiB cap.
- [x] T008 [US2] Add `src/agent_harness/commands.py` with the fixed test command, a timeout, an output cap, and Jest's JSON result counts.
- [x] T009 [US2] Add the harness Jest configuration and network-guard setup file that make `http`, `https`, `net`, and the global `fetch` throw.
- [x] T010 [P] [US2] Add refusal tests: paths outside the allowlist, `..` and link escapes, oversized content, and any command other than the fixed one.
- [x] T011 [P] [US2] Add a test that a Jest test making a real request fails under the guard.

## Phase 4 — User Story 1: make a scoped change that passes tests (P1)

**Goal** The agent writes the Books store test and the grader scores it.

**Independent test** The quickstart's phase 3 and phase 4 checks.

- [x] T012 [US1] Add `benchmarks/coding_grader/` with the six mutants of `useBookStore.js` and the pass rule. Keep it out of every agent-readable path.
- [x] T013 [US1] Add an operator-written reference test and an empty test, and an offline grader check that the reference catches all six mutants and the empty test catches none.
- [x] T014 [US1] Add the write and run tools to the agent loop in `src/agent_harness/runtime.py`, opt-in, with default runs unchanged.
- [x] T015 [US1] Add `benchmarks/coding_task.py` with `prepare` and `run` from contracts/coding-task-cli.md, printing the diff for review.
- [x] T016 [US1] Run the first live task with `--preset spec003 --keep` and record it in `docs/experiments/coding-books-store-test.md`. Three runs, none passing yet. The boundary held in all of them.
- [x] T022 [US1] Name the example test in the task text and keep the 8192-token context, then rerun. Runs 4 and 5: a correct Jest test except one import path the model could not fix by rewriting the file.
- [x] T023 [US1] Decide: add a targeted edit tool, or record the import-path failure as the model's limit and move on. Decision: add `replace_text` behind `--text-edits`; runs 6-8 in docs/experiments/coding-books-store-test.md. The task still fails on the import path.
- [x] T024 [US1] Add general harness rules behind flags (`--module-hints`, `--read-imports`, `--edit-limit`, `--call-seconds`), add the held-out `resume-store-test` task and grader, rerun Books once and the held-out task once, then stop tuning. Result: the model now reads the code under test, best Books run 3 of 4 tests; neither task passes. Recorded as the model's limit.
- [x] T025 [US1] Compare longer limits (`--preset patient`) with a larger model (`qwen3-coder:30b`, approved by digest) on both tasks, in docs/experiments/coding-limits-and-models.md. Result: the 30B passes the held-out Resume task (6/6 under normal limits) and writes a passing Books test (4/6 mutants); longer limits help neither model.
- [x] T017 [US1] Repeat the run and record whether the outcome matches (SC-003). Used `qwen3-coder:30b --preset normal`, three runs per task: Resume passed 3 of 3 with a byte-identical test; Books passed on the real store 3 of 3 with 4, 3 and 3 mutants caught (runs 2 and 3 identical).
- [x] T026 [US1] Add `--test-guidance` (four general test-writing conventions) and run `qwen3-coder:30b --preset normal` with it, three runs per task. Result: Books 5/6 mutants in 3 of 3 runs (up from 3-4); Resume needs one more fix cycle and passes 6/6 with a 600 s run and 300 s per reply.
- [x] T027 [US1] Add `--unattended` (keep awake, start Ollama, cold-load warm-up, infrastructure-only retries) and the `auto` preset, and repeat it on both tasks. Result: safeguards worked (Ollama started from down, 26.6 s load); Books 4, 4, 5 of 6 mutants; Resume passed 1 of 3. The guidance is followed inconsistently, so `auto` is not yet better than `normal`.
- [x] T028 [US1] Add `check_tests` behind `--mutation-check` (generic mutations of the functions the tests call, survivors reported with line numbers, file restored exactly), the `checked` preset, and `benchmarks/mutation_probe.py`; run it three times per task. Result: Books 1 of 3 passing (5/6 mutants), Resume 0 of 3. The check helps weak passing tests, but the runs failed earlier, on tests that share store state.
- [x] T029 [US1] Add the isolation check behind `--isolation-check` (rerun each failing test alone; name tests that pass alone but fail together), `failed_tests` in Jest results, the `isolated` preset, and `--isolation` in the probe; run it three times per task. Result: Books passes on the real store 3 of 3 with 5/6 mutants each; Resume passes 2 of 3 (6/6).
- [x] T030 [US1] After close, for [issue #6](https://github.com/anthonyv449/local-agent-harness/issues/6): make `check_tests` leave out one property at a time from objects passed to calls, raise its limit to 20, and report changes it did not try. Verified offline and with `benchmarks/mutation_probe.py`: a Books test that starts at index 0 goes from 12 of 12 to 15 of 16, naming the index reset.
- [ ] T031 [US1] Repeat `--preset isolated` three times per task with the T030 check and record the scores. Needs the owner's PC with Ollama.

## Phase 5 — User Story 3: compare runs and agents fairly (P2)

- [x] T018 [P] [US3] Record task id, commit, allowlists, budgets, model settings, and grader version in each trace. Every run's `pilot` event records them, plus model digest, preset, every harness flag and the attempt number.
- [ ] T019 [US3] Package the task text, readable files, and grader so an external agent can take the same task for milestone 5. **Moved** to [issue #5](https://github.com/anthonyv449/local-agent-harness/issues/5) when spec 004 closed, with the planned Ergo comparison.

## Phase 6 — Polish

- [x] T020 Document the coding task in README.md.
- [x] T021 Link each experiment note from spec.md and update the spec status and ROADMAP.md when SC-001 to SC-004 are met. Closed 2026-12-01 with the status of each criterion recorded in spec.md.

## Dependencies

- Phase 1 → Phase 2 → Phases 3 and 4.
- T012 and T013 can start once Phase 2 is done.
- T014 needs T007 and T008. T016 needs every earlier task.
- Phase 5 can start after T015.

## Implementation strategy

Build and test the boundary before any live run. The agent gets write access only after Phases 2 and 3 pass offline. Then one live task, one repeat, and packaging for milestone 5.
