# Tasks — Coding tasks on any repository

**Input** [spec.md](spec.md), [plan.md](plan.md), [contracts/](contracts/)

Tasks for a later phase are added when it starts.

## Phase 1 — Tools behind `execute` (US5)

- [x] T001 Add `ToolResult`, `Reminder`, and `Toolset` in `src/agent_harness/tools.py`.
- [x] T002 Move the coding tools and their reminders into `src/agent_harness/coding_toolset.py` with no behavior change.
- [x] T003 Compare old and new loops on 4,000 random scripted runs: messages, tool schemas, trace, answer, and error. All identical. The comparison script needs the old code, so it is not kept here.
- [x] T004 Pass toolsets to `run()` and remove its 11 coding parameters.
- [x] T005 Report a tool crash to the agent and stop after two in a row (FR-025).
- [x] T006 Treat only the harness's own codes as refusals. Before, a locked file or a broken test report counted as a refusal, and its message went to the trace.
- [x] T007 Add `tests/test_toolset.py`, including a toolset unrelated to code (SC-006).
- [x] T008 Run Books and Resume once each on the operator's PC with `isolated`, and compare with spec 004's results. At `c9f2280` both pairs scored Books 3/6 and Resume 0/6, below the earlier bests of 5/6 and 6/6. [Results and separate checkpoint experiment](../../docs/experiments/passing-test-checkpoint.md). This comparison does not satisfy the later three-run SC-001 check.

## Before later phases

- [ ] T009 Finish the [disconnected .NET check](quickstart.md#1-net-check) before phase 4. [Windows cache-only check](research.md#8-net-on-windows): 23/23 passed after a full build; a restore alone was insufficient. Absolute TRX path verified and sanitized sample saved. No adapter was disconnected.
- [x] T010 Owner approved omitting tracked secrets by default. Run copies omit recognized names and report a count.

## Phase 2 — Task files and the command (US1, FR-001 to FR-007)

- [x] T011 Validate an explicit external TOML task file, including nested keys and exact paths, before preparing or running anything.
- [x] T012 Move Books and Resume to `tasks/` and keep the benchmark wrappers and hidden graders. Compared every previous task field with `2c1b0a6`: both identical.
- [x] T013 Pin the prepared commit; key bases by checkout, commit, commands and linked folders. Check manifests, dependency changes, and owner status.
- [x] T014 Provide `python -m agent_harness.coding` and `agent-harness-code`. Support guarded Jest, the original presets and limits, optional checkpoints, saved sessions, and `unverified` without a grader.
- [x] T015 Exercise a new fixture repository with a scripted model. A separate scripted smoke run on the pinned website passed the new test with no new suite failures, left owner and base unchanged and exited 3 (`unverified`). Two existing suites were already failing. This is not a live model score.

## Phase 3 — Boundary (US2, FR-008 to FR-011, FR-017)

- [x] T016 Resolve `files.read` patterns at the pinned commit. Keep writes exact. Skip and count binary, too large, and non-UTF-8 files.
- [x] T017 Refuse `.git`, dependency folders, and common secret files even when a pattern matches. Omit tracked secrets from copies and report a count.
- [x] T018 Limit an edit by the changed region, with a recorded 1 MiB file cap. A small change in a file larger than 16 KiB is allowed.
- [x] T019 Compare the run with Git using a temporary index and object store. Ignore files covered by the pinned `.gitignore`, withhold the patch when the write list is broken, and copy the owner's `core.autocrlf` into new base clones.
- [x] T020 Add `--patch-out` and offline tests for patterns, secrets, edit size, ignored files, and `git apply --check` with `core.autocrlf` on and off.
