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

- [ ] T009 Run the .NET check in [quickstart.md](quickstart.md#1-net-check) on the operator's PC. Needed for phase 4.
- [ ] T010 Owner decides whether run copies leave out tracked secret files. Needed for phase 3.
