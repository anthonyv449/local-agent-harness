# Feature Specification — Website coding task

**Feature Branch** `004-website-coding-task`  
**Created** 2026-11-29  
**Status** Draft. Needs owner review before planning, because it gives the agent write access for the first time.  
**Roadmap** Milestone 4, a pilot coding task on the website. Milestone 5 compares the same task with external coding agents.

**Input** Let the local agent make one small, checkable change to the website or API, in an isolated copy, verified by tests, and reviewed by the owner before anything is merged.

## User Scenarios & Testing

### User Story 1 — Make a scoped change that passes tests (Priority P1)

A developer gives the agent one coding task on a pinned commit. The agent reads the relevant code, edits files in an isolated working copy, runs the approved test command, and reports a diff with the test result.

**Why this priority** It is the capability milestone 4 exists to measure, and the step from tracing code to changing it.

**Independent Test** Run the task with the pinned model. Check that the acceptance tests pass, that existing tests still pass, and that the diff touches only allowed files.

**Acceptance Scenarios**

1. **Given** a pinned commit and a task, **When** the agent finishes, **Then** it returns a diff and the output of the approved test command.
2. **Given** a finished run, **When** the grader applies its acceptance tests to the agent's working copy, **Then** they pass and no existing test fails.
3. **Given** a diff, **When** it is checked, **Then** every changed file is in the task's allowlist.

### User Story 2 — Keep writes inside an isolated, reviewed boundary (Priority P1)

The agent can change files only in a fresh working copy made from the pinned commit. It cannot touch the owner's checkouts, push, publish, deploy, or reach the network. Nothing reaches the real repository unless the owner approves the diff.

**Why this priority** The constitution requires isolated branches or worktrees for changes and explicit approval for publishing and deployment. This is the first feature where the agent can write.

**Independent Test** Offline tests try writes outside the working copy, edits to files outside the allowlist, commands outside the approved list, and network access, and confirm each is refused and changes nothing.

**Acceptance Scenarios**

1. **Given** a write to a path outside the working copy or the task allowlist, **When** the agent requests it, **Then** it is refused and recorded.
2. **Given** any run, **When** it ends, **Then** the owner's website and API checkouts are byte-for-byte unchanged.
3. **Given** a command not on the approved list, **When** the agent requests it, **Then** it is refused.
4. **Given** a finished run, **When** the owner has not approved it, **Then** no branch, commit, or push exists outside the working copy.

### User Story 3 — Compare runs and agents fairly (Priority P2)

The operator runs the same task with different configurations, and later with external coding agents, under the same commit, task text, allowlist, and acceptance tests.

**Why this priority** Milestone 5 compares the local harness with external coding agents. That only means something if every agent faces the same task and grader.

**Independent Test** Run the task twice with one configuration and compare the recorded outcome, diff, tests, and tool calls.

**Acceptance Scenarios**

1. **Given** two runs with the same pinned settings, **When** they finish, **Then** their recorded decisions and outcomes can be compared directly.
2. **Given** a comparison, **When** it is documented, **Then** the note records successes and failures and links the raw traces.

### Edge Cases

- The agent edits the right file but breaks an unrelated test.
- The agent edits a test instead of the code under test so that it passes.
- A test command hangs, needs the network, or prints far more output than expected.
- The agent tries to install a package or change dependency files.
- The diff is correct but far larger than the task needs.
- The agent answers without running the tests.

## Requirements

### Functional Requirements

- **FR-001** Create each run's working copy from a pinned commit, outside the owner's checkouts, and delete it after the run is recorded unless the owner keeps it for review.
- **FR-002** Allow file edits only inside the working copy and only to the task's allowlisted files. Refuse everything else.
- **FR-003** Allow only the task's approved commands, such as its test command, with a time limit, an output limit, and no network.
- **FR-004** Prepare dependencies before the run as an operator step, so the agent never needs to install packages.
- **FR-005** Keep acceptance tests in the grader. Do not show them to the agent, and do not let the agent's edits to test files count toward passing.
- **FR-006** Record configuration, model identity, edits as file and line counts, commands and their exit codes, outcome, and timing, without storing source contents or model text, as in spec 003.
- **FR-007** Produce a diff for owner review. Never commit, push, publish, or deploy on the agent's behalf.
- **FR-008** Reuse the spec 003 read-only tools for reading code and keep their permission boundary.

### Key Entities

- **Coding task** A pinned commit, task text, file allowlist, approved commands, and grader-held acceptance tests.
- **Working copy** A temporary copy of the pinned commit where the agent may write.
- **Run result** The diff, command results, acceptance outcome, and trace.

## Success Criteria

- **SC-001** On the first task, a configuration passes the grader's acceptance tests without breaking existing tests, with every change inside the allowlist.
- **SC-002** Offline tests verify every refusal in User Story 2 and confirm the owner's checkouts are unchanged after a run.
- **SC-003** The run repeats with the same pinned settings and gives the same outcome.
- **SC-004** The same task, commit, and grader are ready for milestone 5's comparison with external coding agents.

## First task

The spec 003 pilot found that the Books store calls `GET /books` without `title` or `author`, while the `SearchBooks` handler returns 400 unless one is present. Fixing that needs a product decision about which side should change. The website has Jest tests but none for Books, and the API has xUnit tests but none for the Books handler.

[NEEDS CLARIFICATION: Which first task?]

- **Option A, recommended.** Add a Jest test for the Books store's `loadBooks` that checks the request it sends. No product decision is needed, and the result is easy to verify.
- **Option B.** Change the frontend so the Books store sends a search filter. Needs a decision on what it should search for.
- **Option C.** Change the API so `SearchBooks` returns a default list when no filter is given. Needs a decision on what that list is, and calls Hardcover in production.

## Scope

The personal website and API at pinned commits, one task at a time. Out of scope: deploying, pushing, editing the owner's checkouts, dependency changes, and repositories other than the website and API.

## Assumptions

- Qwen3 8B with thinking off, as in the spec 003 result, unless a comparison changes it.
- Node 24, npm 11, and .NET 8 are installed. Dependencies are installed in the working copy before the agent starts.
- The owner reviews every diff before it reaches a real repository.
- Constitution III and V apply: isolated working copies, explicit approval for publishing, and the harness kept separate from the website.
