# Implementation Plan — Website coding task

**Branch** `004-website-coding-task` | **Date** 2026-11-29 | **Spec** [spec.md](spec.md)

**Roadmap** Milestone 4. Its task and grader become the shared test for milestone 5's comparison with external coding agents.

## Summary

Give the agent write access for the first time, inside a boundary the harness enforces. Each run gets a fresh working copy of the pinned website commit, outside the owner's checkout, with dependencies prepared beforehand. The agent can read a short list of files, write one new test file, and run one fixed test command that cannot reach the network. The first task is a Jest test for the Books store's `loadBooks`. A grader keeps hidden mutants of the store and checks that the agent's test passes on the real code and fails on the mutants. The owner gets a diff to review. Nothing is committed or pushed.

## Technical Context

- **Language** Python 3.12 harness, standard library only. The task itself is JavaScript run by Jest.
- **Inference** Qwen3 8B, thinking off, greedy, seed 42, as in `--preset spec003`, unless a comparison changes it.
- **Target repository** Personal website at pinned commit `bc8b54fc`. Node 24.19, npm 11.17, Jest 29 with jsdom and babel-jest from the repository's own configuration.
- **Platform** Windows 11, PowerShell 5.1. Working copies live under a harness-owned folder outside the owner's checkouts.
- **Testing** `unittest` with scripted models for every boundary rule. Live runs through a new `benchmarks/coding_task.py`.
- **Budgets** Tool calls, turns, a run deadline, and a per-command timeout and output limit, each recorded.

No open clarifications remain. Decisions are recorded in [research.md](research.md).

## Constitution Check

| Principle | Status |
|---|---|
| I. Own the agent loop | Pass. Working copies, the write allowlist, the command runner, and grading live in harness code. |
| II. Reuse supporting technology | Pass. Uses the repository's own Jest setup, git for copies, and the spec 003 loop and claim tools. |
| III. Enforce permissions in code | Pass. Writes are refused outside one allowlisted path in a fresh copy. One fixed command runs with a network guard, time limit, and output limit. The owner reviews every diff. Nothing is committed, pushed, or deployed. |
| IV. Measure outcomes | Pass. Runs record edits as sizes and line counts, command exit codes, and Jest result counts, never file contents or model text. |
| V. Keep requirements and evidence together | Pass. The harness stays in its own repository. Results go to `docs/experiments` and link to this spec. |

Post-design re-check: still passes. The network guard covers code that Jest runs, not the operating system. Research records that limit.

## Project Structure

### Documentation

```text
specs/004-website-coding-task/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── coding-tools.md
│   └── coding-task-cli.md
└── checklists/requirements.md
```

### Source code

```text
src/agent_harness/
├── workspace.py        # new: prepared base, fresh working copies, write allowlist, diff
├── commands.py         # new: fixed command runner with timeout, output cap, network guard
└── runtime.py          # existing loop, plus the write and run tools
benchmarks/
├── coding_task.py      # new: runs a coding task and records the trace
├── coding_tasks.py     # new: task definitions
└── coding_grader/      # new: grader-held mutants and scoring, never shown to the agent
tests/test_agent.py     # boundary, runner, and grader tests
docs/experiments/       # results
```

## Phases

1. **Working copies.** Prepare a base copy of the pinned commit with dependencies, once per commit. Make a fresh working copy per run. Check that the owner's checkout is unchanged.
2. **Write and run tools.** One write tool limited to the allowlist. One run tool for the fixed test command, with the network guard and limits.
3. **Grader.** Hidden mutants of `useBookStore.js` and scoring: the agent's test must pass on the real store and fail on the mutants.
4. **First live run.** The Books test task with the spec 003 model settings, recorded with its diff for owner review.
5. **Repeat** the run for SC-003.
6. **Package the task** so external agents can take it in milestone 5 with the same text and grader.

Each phase ends with offline tests. Phase 4 onward adds an experiment note.

## Complexity Tracking

No constitution violations to justify.
