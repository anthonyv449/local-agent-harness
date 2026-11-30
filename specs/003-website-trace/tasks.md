# Tasks — Read-only website trace

**Input** [spec.md](spec.md), [plan.md](plan.md), [research.md](research.md), [data-model.md](data-model.md), [contracts/](contracts/), [quickstart.md](quickstart.md)

**Tests** The spec requires offline tests for the boundary and defaults (SC-002) and live comparisons for every strategy (SC-003), so both are included.

## Format

`[ID] [P?] [Story] Description`. `[P]` means the task can run in parallel with others in its phase. Story labels map to the spec's user stories.

## Phase 1 — Setup

- [x] T001 Move the Books and Article task text and link anchors from benchmarks/website_read_only.py into benchmarks/website_tasks.py without changing behavior.
- [x] T002 Add `--trace-out PATH` to benchmarks/website_read_only.py to write the trace as UTF-8 JSON Lines, so Windows PowerShell redirection is not needed.

## Phase 2 — Foundational

These block every user story.

- [x] T003 Define the shared allowlist from research.md in benchmarks/website_tasks.py and add `--shared-allowlist` to benchmarks/website_read_only.py.
- [x] T004 Add the article-viewed, writings-list, and no-backend tasks with the locked expected lines from research.md to benchmarks/website_tasks.py, plus a grader for the no-backend control.
- [x] T005 [P] Add offline tests in tests/test_agent.py that the shared allowlist covers every task's anchor files, that each task's anchors are positive line numbers in allowlisted files, and that the control grader passes a no-backend answer and fails one naming an API route.
- [x] T006 Record Books and Article baselines with the route-enumeration configuration and `--shared-allowlist` in docs/experiments/website-shared-allowlist.md.

**Checkpoint** Shared conditions and locked held-out answers exist. Held-out tasks have not been run.

## Phase 3 — User Story 2: source access stays inside the approved boundary (P1)

**Goal** Offline proof of the permission boundary the pilot tools lacked.

**Independent test** `python -m unittest discover -s tests` passes with the new boundary tests.

- [x] T007 [P] [US2] Add tests in tests/test_agent.py that files outside the allowlist, including tests and migrations, are refused, and that refused calls leave read coverage unchanged.
- [x] T008 [P] [US2] Add a test in tests/test_agent.py that a read returns committed content when the working tree differs, using a temporary Git repository.
- [x] T009 [US2] Add a test in tests/test_agent.py that runs with no strategy flags send the same tool list and system message as before this feature.

## Phase 4 — User Story 1: trace a feature from UI to backend (P1)

**Goal** A configuration without grader knowledge that verifies all three links.

**Independent test** The quickstart checkpoint run on Books, Article, and article-viewed.

### Budget

- [x] T010 [US1] Add a `tool_limit` parameter to run() in src/agent_harness/runtime.py and `--tool-budget N` to benchmarks/website_read_only.py. Default 8.
- [x] T011 [US1] Run the grader-assisted checklist with `--tool-budget 12` on Books and Article and record it in docs/experiments/website-tool-budget.md.

### Reserved recovery

- [x] T012 [US1] Split the budget into exploration and recovery calls in src/agent_harness/runtime.py, so harness-started recovery spends only recovery calls.
- [x] T013 [US1] Add `--recovery-budget N` and `--recover-missing-links` to benchmarks/website_read_only.py. When exploration ends, start the targeted search for each missing link: usage for the UI call, request for the fetch, and handler with route enumeration for the route.
- [x] T014 [P] [US1] Add tests in tests/test_agent.py that recovery still runs after exploration spends its calls and that recovery never exceeds its reserve.
- [x] T015 [US1] Compare reserved recovery with the Phase 2 baseline on Books and Article in docs/experiments/website-reserved-recovery.md.

- [x] T028 [US1] Add `--seconds` to benchmarks/website_read_only.py and record the deadline in the pilot event. Default 120 s, so later runs can raise it to 300 s as a recorded condition.

### Model-tracked links

- [x] T016 [US1] Add the claim_link tool from contracts/source-tools.md to src/agent_harness/committed_sources.py with the read and shape checks.
- [x] T017 [US1] Move to an answer-only turn in src/agent_harness/runtime.py once all three links have accepted claims.
- [x] T018 [P] [US1] Add tests in tests/test_agent.py for accepted claims, each rejection reason, rejections that never name expected lines, and the answer-only switch.
- [x] T019 [US1] Add `--claim-links` to benchmarks/website_read_only.py, rejecting it together with `--link-checklist`, and compare on Books and Article in docs/experiments/website-link-claims.md.

- [x] T029 [US1] Add `--answer-retries N` (default 2) and record it in the pilot event.

- [x] T030 [US1] Clarify the ui_call wording in the claim tool and system prompt, and return plain shape hints that never name expected lines.

### Read windows

- [x] T020 [US1] Add a separate trailing-context setting to src/agent_harness/committed_sources.py and `--window-trail N` to benchmarks/website_read_only.py. Default 5.
- [x] T021 [P] [US1] Add tests in tests/test_agent.py for trailing windows and file-end clipping.
- [x] T022 [US1] Compare a symmetric window on Books and Article in docs/experiments/website-window-edges.md.

- [x] T031 [US1] Add `--free-repeat-reads`, `--search-guidance`, and `--claim-progress` and compare them on Article.
- [x] T032 [US1] Align the Article and Books task prompts. Done 2026-11-29. Article still makes no claims.
- [x] T034 [US1] Inspect one Article run's early answers locally, without committing them, to find out why it never calls claim_link.
- [x] T035 [US1] Add `--split-member-queries` and compare it with and without claim progress on Article.
- [x] T036 [US1] After an early answer, require a structured search, read, or claim, and show claim progress only after both repositories are open. Result: worse on both tasks. Kept off.
- [x] T033 [US1] Decide whether a loader's `getState()` call counts as the UI call. Decision 2026-11-29: it does not. The grader is unchanged and the claim check now rejects lines whose only store use is `getState()`.

- [x] T037 [US1] Add approved-model selection with pinned digests and a thinking setting, and run stage 1: Qwen3 8B without thinking.
- [x] T038 [US1] Decide whether the Books fetch link also accepts the URL line, `useBookStore.js:12`. Decision 2026-11-29: yes. The fetch link is the store line that builds the request URL or sends it, for every task.
- [x] T040 [US1] Make re-claiming an accepted link free under `--free-repeat-reads`.
- [x] T039 [US1] Stage 2: Qwen3 8B with thinking on. Result: slower on both tasks and worse on Article. Thinking stays off for spec 003.
- [x] T041 [US1] Refuse claims on unread lines without spending a call, and test a 16-call budget. Article now reaches the route step.
- [x] T042 [US1] Retry once on an empty reply, and allow route enumeration for handler-intent searches in claim mode. Article hit the 120 s deadline with UI and fetch claimed.

- [x] T043 [US1] Rerun Article with a 300 s deadline. Same decisions, tool limit at 30.6 s. The earlier deadline came from slow model calls, not agent behavior.
- [x] T044 [US1] Steer route searches to handler intent, list routes by class name, add the chain check and explicit answer fields, and recheck Books.

### Checkpoint

- [x] T023 [US1] Run the best configuration on all five tasks twice and record SC-001 and SC-004 in docs/experiments/website-trace-checkpoint.md. Books, Article, and Writings list pass twice. Article viewed and the no-backend control fail.
- [x] T045 [US1] Let a claim state that a link does not exist, accepted only with checkable evidence, so the no-backend control can pass. The control passes twice.
- [x] T046 [US1] Refuse an identical repeat of a rejected claim without spending a call. Article viewed now claims its route. Repeated on all five tasks with identical decisions.

- [x] T047 [US3] Add `--preset spec003` for the final configuration, with a test that it matches the recorded flags.

## Phase 5 — User Story 3: compare strategies under identical conditions (P2)

**Goal** Every comparison is reproducible and complete.

- [x] T024 [P] [US3] Record the allowlist name, budget split, and all strategy flags in the pilot event in benchmarks/website_read_only.py.
- [x] T025 [US3] Document the new flags in README.md.

## Phase 6 — Polish

- [x] T026 Link each new experiment note from the spec's evidence history in specs/003-website-trace/spec.md.
- [x] T027 Update the spec status and ROADMAP.md when SC-001 through SC-005 are met.

## Dependencies

- Phase 1 → Phase 2 → Phases 3 and 4.
- Phase 3 can run alongside Phase 4.
- Within Phase 4, budget comes before reserved recovery, then link claims, then read windows, then the checkpoint. Each comparison uses the latest accepted configuration as its baseline.
- Phase 5 can start any time after T010.

## Parallel examples

- After T004: T005 and T007–T009 touch only tests and can run together.
- After T013: T014 can run while the live comparison in T015 runs.

## Implementation strategy

Deliver Phases 1–3 first. They establish fair conditions and the boundary proof without changing agent behavior. Then add one Phase 4 strategy at a time, keeping each opt-in and comparing it before stacking the next. Run held-out tasks only in T023.
