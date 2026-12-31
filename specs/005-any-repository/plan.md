# Implementation Plan — Coding tasks on any repository

**Branch** `005-any-repository` | **Date** 2026-12-31 | **Spec** [spec.md](spec.md)

**Roadmap** Finishes milestone 4. Its toolset interface is also what a later, non-coding agent would build on.

## Summary

Run the coding agent on any local Git repository from one task file. First move the coding tools out of the loop and behind an `execute` call, with no change to what the model sees. Then replace the parts tied to the website one at a time: task definitions, base copies, test runner, changed-file check, and code search. A Python API and a .NET API should both need only a new task file.

## Before building

| Check | Who | Why |
|---|---|---|
| Merge #7, #8, #9, and #10 | Owner | The plan starts from `main` with all four. They merge together cleanly. |
| Run the .NET check in [quickstart.md](quickstart.md#1-net-check) on the Windows PC | Owner | Decision 3 depends on it. It could not run where this plan was written, because .NET could not be installed there. |
| Answer the question below | Owner | It adds a rule the spec does not have |

**Open question: should run copies leave out tracked secret files?** FR-009 stops the agent from reading files such as `local.settings.json`, but each run copies every tracked file. A test the agent wrote could still open one and print it, which would put it in the tool result and the saved session. Recommended: leave these files out of run copies and report how many were left out. The cost is that a project whose tests need such a file would fail its first check and need the file named in the task. This lowers the risk but does not remove it, since tests run with the operator's file access.

## Technical Context

- **Language** Python 3.12, standard library only. `tomllib` reads task files and `xml.etree` reads test reports.
- **Inference** `qwen3-coder:30b` with the `isolated` preset, through the existing Ollama client.
- **Target repositories** `personal-website` (JavaScript, Jest) and `personal-website-api` (C#, .NET 8, xUnit).
- **Platform** Windows 11, PowerShell 5.1. Offline tests also pass on Linux.
- **Storage** Base and run copies under `~/.local-agent-harness/work`, and saved sessions from spec 006.
- **Testing** `unittest` with scripted models and small fixture repositories. Live runs on the operator's PC.
- **Constraints** Starting prompt stays under about 1,000 tokens. Base folder names stay 12 characters, because `node_modules` paths are already close to the Windows length limit.

Design choices and what was tested are in [research.md](research.md).

## Constitution Check

Checked against version 2.0.0, which arrives with #10.

| Principle | Status |
|---|---|
| I. Own the agent loop | Pass. The loop still owns conversation, budgets, and limits. Toolsets are native code in this repository. |
| II. Reuse supporting technology | Pass. Git produces the patch and changed-file list. Test tools produce their own reports. |
| III. Enforce permissions in code | Pass. Each toolset checks its own calls. The task file is the only source of permission. Nothing is committed or pushed. |
| IV. Measure outcomes | Pass. Traces keep sizes, counts, and error types only. Conversations go to the private session store. |
| V. Keep requirements and evidence together | Pass. Task files live here or outside the target repository. |

Post-design re-check: still passes.

## Project Structure

```text
src/agent_harness/
├── tools.py             # new: ToolResult, Reminder, Toolset
├── coding_toolset.py    # new: read, write, edit, run_tests, check_tests, and their reminders
├── search_toolset.py    # new: general search for coding tasks
├── snapshot.py          # new: committed-file boundary, from committed_sources.py
├── search.py            # new: search and windows, from committed_sources.py
├── profiles/website.py  # new: request, route, and link rules for the website stack
├── committed_sources.py # kept as the spec 003 entry point, built from the three above
├── task_file.py         # new: load and validate a task file
├── runners.py           # new: Jest and general command runners, report readers
├── patches.py           # new: changed files and patch, through Git
├── coding.py            # new: prepare and run commands
├── workspace.py         # base key, linked folders, secret files, edit limit
└── runtime.py           # calls toolsets; coding branches removed
tasks/                   # new: the two spec 004 tasks and the API task
benchmarks/coding_task.py, coding_tasks.py  # thin wrappers; TASKS stays importable
```

## Phases

Each phase is one pull request and ends with the offline suite passing.

1. **Tools behind `execute`** (US5, FR-024, FR-025). Two commits, so the risky part is easy to review:
   - Move the coding branches out of `runtime.py` with no behavior change. In `main` at `be1160b` these are the setup at lines 221–258, the reminders at 359–393, and the dispatch at 459–534. Replay old and new loops on random scripted runs and require identical messages, schemas, and traces.
   - Then add the crash rule. This changes one test on purpose: `test_a_model_failure_and_a_crash_are_recorded` from #10 expects a crash to end the run.
2. **Task files and the command** (US1, FR-001 to FR-007). Load and validate TOML, key base copies by repository, commit, and preparation, and add `prepare` and `run`. Jest only. Both spec 004 tasks load from files to the same definitions.
3. **Boundary** (US2, FR-008 to FR-011, FR-017). Readable patterns, secret files, edit size by change, and the changed-file check and patch through Git.
4. **Runners and outcomes** (US4, FR-012 to FR-016, FR-018). JUnit and TRX reports, the unguarded opt-in, the first test run before the model loads, acceptance checks, and the four outcomes.
5. **Search** (US3, FR-019 to FR-021). Split `committed_sources.py` with every spec 003 test unchanged, then add general search as its own toolset.
6. **Live runs** (SC-001, SC-002, SC-005). Three runs of each spec 004 task, then three of the API task. Record all of them, including failures.

The harness is useful on your own JavaScript repositories after phase 3 and on other languages after phase 4.

## Risks

| Risk | Response |
|---|---|
| Building the API project in a fresh copy needs the network. The Azure Functions SDK is expected to restore a generated project during a build. | The .NET check shows this first. The task already declares its network unguarded, so it would still run, only slower and not offline. |
| `--no-restore`, used in the spec's example, probably fails in a fresh copy | Restore during the test command instead, from the local package cache. See [research.md](research.md#8-net-not-tested). |
| Git line-ending settings on Windows change the patch | Test the patch on Windows with `core.autocrlf` both on and off in phase 3 |
| Moving the tools changes model behavior without anyone noticing | The replay comparison in phase 1, then SC-001's live runs |
| Existing base copies stop matching | Expected. Prepare each once more, because the key now includes preparation settings. |

## Not included

- Moving the fixture and tracing tools behind the interface. Decision 9 explains why.
- Resuming runs and the lessons table (spec 006 and later).
- Finding an example test for the agent automatically, which the harness comparison suggested. It is worth its own measured experiment once this works.

## Complexity Tracking

No constitution violations to justify.
