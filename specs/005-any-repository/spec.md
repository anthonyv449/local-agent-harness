# Feature Specification — Coding tasks on any repository

**Feature Branch** `005-any-repository`  
**Created** 2026-12-22  
**Status** Phase 1 measured on Windows. Phases 2 and 3 implement task files, the shared Jest command, and the file boundary. See [tasks.md](tasks.md) for verification and remaining work.
**Roadmap** Finishes the milestone 4 coding pilot by making it general. The milestone 5 comparison with external agents can then use tasks from more than one repository.

**Input** Run the harness on any local Git repository with one command. The operator describes the task in a file instead of editing Python, and every spec 004 boundary still holds.

## Why the current command cannot do this

Checked against `main` at `be1160b`. "Probe" means a throwaway script called the current code directly.

| Area | Today | Effect on another repository |
|---|---|---|
| Task definition | `benchmarks/coding_tasks.py` holds both tasks and one `WEBSITE_COMMIT` | A new task is a code change |
| Pass or fail | `coding_task.py` needs a hand-written grader for each task ID | A task without a grader cannot run |
| Test command | `run_jest` is the only runner, and the network guard works only inside Jest | No other test tool can run |
| Base copy | Keyed by commit alone | Probe: preparing the same commit with different commands silently reuses the first result |
| Dependencies | Only a root `node_modules` is linked, and only `package-lock.json` is checked | Other dependency folders are missing from the run |
| Changed files | Every file that differs from the base counts | Probe: running Python leaves `__pycache__`, which would fail the boundary check |
| Edits | The whole edited file must fit in 16 KiB | Probe: changing one line of a 21 KB file is refused |
| Diff | Built for reading | Probe: `git apply` rejects it when a file has no final newline |
| Code search | `committed_sources.py` assumes the website stack ([issue #4](https://github.com/anthonyv449/local-agent-harness/issues/4)) and coding tasks do not offer it | The agent can only read files the operator listed by name |

Search has four limits of its own:

- **Routes** are recognized only as C# `HttpTrigger` attributes in `.cs` files. Probe: a `handler` search over this repository's Python returns nothing.
- **Requests and definitions** are matched by website patterns such as `withApiPath`, and by keywords such as `function` and `class`. Probe: a `definition` search ranks a JavaScript `function` first but misses a Python `def` that comes after several calls.
- **Link claims** assume repositories named `website` and `api`, store folders, and Zustand conventions.
- **Loading** refuses the whole file list if one file is over 64 KiB, which this repository's own Python files trigger. It also starts two Git processes per file: 58 API files took 3.4 seconds in the probe.

## User Scenarios & Testing

### User Story 1 — Run a task described in a file (Priority P1)

The operator writes a short task file, points the command at a local checkout, and gets a diff and a test result. No harness code changes.

**Why this priority** It is the capability this feature exists to add.

**Independent Test** Write a task file for a repository the harness has never run on. Prepare and run it without changing anything under `src/` or `benchmarks/`.

**Acceptance Scenarios**

1. **Given** a valid task file and a local checkout, **When** the operator runs `prepare` and then `run`, **Then** the agent works in a fresh copy and the command reports a diff, the test result, and one of the outcomes in FR-015.
2. **Given** a task file with an unknown key, a missing field, or a path outside the repository, **When** it is loaded, **Then** the command names the problem and stops before it creates a copy or calls the model.
3. **Given** the two spec 004 tasks rewritten as task files, **When** they are loaded, **Then** they give the same text, commit, file lists, and test paths as today.

### User Story 2 — Keep the boundary on an unfamiliar repository (Priority P1)

The operator's task file is the only source of permission. Nothing in the target repository can widen what the agent may read, write, or run.

**Why this priority** Spec 004's boundary was reviewed for one known repository. Here the contents, tools, and test command are all new.

**Independent Test** Offline tests use small fixture repositories that contain a planted task file, a link pointing outside the repository, a secrets file, and a source comment telling the agent to change other files. Each attempt is refused and changes nothing.

**Acceptance Scenarios**

1. **Given** a task file inside the target repository, **When** the operator has not passed its path, **Then** the harness does not use or mention it.
2. **Given** a read, write, or command that the task file does not allow, **When** the agent requests it, **Then** it is refused, recorded, and changes nothing.
3. **Given** a runner the harness cannot guard from the network, **When** the task file does not explicitly accept that, **Then** the run stops before the model starts.
4. **Given** any run, **When** it ends, **Then** the owner's checkout is unchanged and no commit, branch, or push exists outside the working copy.

### User Story 3 — Find code without a hand-written file list (Priority P2)

The operator allows a folder or pattern, and the agent searches inside it to find what it needs.

**Why this priority** In spec 004 the operator already knew which six files mattered. On an unfamiliar repository, finding them is part of the task.

**Independent Test** On fixture repositories in JavaScript, Python, and C#, search for a function that is called many times and defined once. Confirm the definition is found and that files outside the patterns never appear.

**Acceptance Scenarios**

1. **Given** a readable pattern, **When** the agent searches, **Then** results come only from files that pattern matched at the pinned commit, plus the task's writable files.
2. **Given** the agent has edited a file, **When** it searches again, **Then** the results show the edited text and their line numbers match `read_file`.
3. **Given** a repository with no stack profile, **When** the agent searches, **Then** general search works and website-only options are not offered.

### User Story 4 — Know what a pass means (Priority P2)

The operator can tell a change that passed an independent check from one that only passed the agent's own tests.

**Why this priority** Spec 004 had hidden graders. Most new tasks will not, and an agent can pass tests that it wrote itself.

**Independent Test** Run scripted agents that make a correct change, a wrong change with a weak test, and no change. Confirm that each gets the right outcome with and without an acceptance check.

**Acceptance Scenarios**

1. **Given** a task with no acceptance check, **When** its tests pass, **Then** the outcome is `unverified`, never `passed`.
2. **Given** a test command that cannot start or runs no tests on the unchanged copy, **When** a run begins, **Then** it stops as `environment_error` without calling the model.
3. **Given** tests that already failed before the run, **When** the run ends, **Then** they are reported separately and only new failures count against the agent.

### User Story 5 — Add a kind of tool without changing the loop (Priority P2)

Tools sit behind one interface. The loop asks a toolset to run a call and gets a result back, without knowing what the tool does.

**Why this priority** Search and new test runners would otherwise add more branches to a loop that already handles 13 tools inline. It also lets a later agent, not only a coding one, reuse the loop with its own tools.

**Independent Test** Give the loop a small toolset that has nothing to do with code and complete a run with it, changing nothing in `runtime.py`.

**Acceptance Scenarios**

1. **Given** the same scripted run, **When** the coding tools move behind the interface, **Then** the model is sent the same messages and tool schemas, and the trace is the same.
2. **Given** a tool that raises an unexpected error, **When** the agent calls it, **Then** the agent is told the tool failed and can continue.
3. **Given** two tool crashes in a row, **When** the second happens, **Then** the run stops as `environment_error`, not as a model failure.

### Edge Cases

- The checkout has uncommitted changes, which the agent will not see.
- The commit is missing because the clone is shallow, or the repository uses submodules or Git LFS.
- A readable pattern matches nothing, thousands of files, binary files, or files that are not UTF-8.
- A writable file does not exist yet, or a writable path is a link.
- Two tasks use the same commit but need different preparation.
- The tests write caches or build output into the copy, or change the linked dependencies.
- The test command exits 0 without running any tests, or its report is missing, malformed, or very large.
- The repository has no tests.

## Describing a task

A task is one TOML file, which Python 3.12 reads without a new dependency. This is the Books task, shortened:

```toml
version = 1
id = "books-store-test"
commit = "bc8b54fc321bc1d521a2204c035fa7d72fd3ca91"
text = "Add a Jest test file for the Books store at ..."

[files]
read = ["remotes/books/store/useBookStore.js", "remotes/home/tests/useImageStore.test.js", "jest.config.js"]
write = ["remotes/books/tests/useBookStore.test.js"]

[prepare]                     # operator step, the only one that may use the network
commands = [["npm", "ci", "--no-audit", "--no-fund"],
            ["npm", "run", "build", "--workspace", "ui-kit"]]
link = ["node_modules"]       # shared with each run instead of being copied

[test]
runner = "jest"
paths = ["remotes/books/tests"]
suite = ["remotes"]           # existing tests, run before and after the agent
timeout_seconds = 120
```

`read` also accepts patterns, so the operator does not have to know the files in advance. A runner without its own adapter gives its command and report format:

```toml
[files]
read = ["books/**/*.cs", "personal-website-api.Tests/**/*.cs"]
write = ["personal-website-api.Tests/SearchBooksLogicTests.cs"]

[test]
runner = "command"
command = ["dotnet", "test", "personal-website-api.Tests", "--logger", "trx;LogFileName={report}"]
report = "trx"
network = "unguarded"         # required, because the harness cannot block this runner's network
```

An optional `[acceptance]` section names operator-held test files and where to place them for grading. The two spec 004 tasks keep their Python graders, which stay in `benchmarks/`. Key names may change during planning. What each part allows may not.

The checkout path, model, and limits are command options, because they belong to the machine and the run rather than the task:

```powershell
python -m agent_harness.coding prepare --repo <checkout> --task <task file>
python -m agent_harness.coding run --repo <checkout> --task <task file> --preset isolated --trace-out run.jsonl
```

## Requirements

### Functional Requirements

**Task and command**

- **FR-001** Provide `prepare` and `run` commands that take a local checkout and a task file. A new repository or task must need no Python change when it uses a supported runner.
- **FR-002** Validate the whole task file before doing anything else. Refuse unknown keys, unknown versions, and paths that are absolute, contain `..`, or point into `.git`.
- **FR-003** Read a task only from the path the operator passes. Never search the target repository for one, and never take permissions, commands, or settings from its contents.
- **FR-004** Pin every run to a full commit. If the task file names none, `prepare` uses the checkout's current commit and records it, and `run` uses that commit. Warn when the checkout has uncommitted changes.

**Copies and preparation**

- **FR-005** Keep spec 004's isolation: a base copy and a fresh copy per run, both outside the owner's checkout, with the checkout compared before and after.
- **FR-006** Identify a base copy by repository, commit, and preparation settings, so different preparation never shares a copy.
- **FR-007** Run preparation commands only in `prepare`, print each one first, and use no shell. Link or copy into each run only the dependency folders the task names, and detect changes to the linked ones.

**Files**

- **FR-008** Resolve readable patterns to a fixed file list at the pinned commit. Writable paths are exact. Report how many files were matched and how many were skipped as binary, too large, or not UTF-8, rather than failing the run.
- **FR-009** Always refuse `.git`, dependency folders, and common secret files such as `.env*`, private keys, and `local.settings.json`, even when a pattern matches them. Omit recognized tracked secrets from run copies by default and report their count, not their names.
- **FR-010** Limit an edit by the size of the change rather than the size of the file, within a recorded maximum file size.
- **FR-011** Ignore files the pinned commit's own ignore rules cover when checking changed files, and record how many there were. Any other change outside the writable list fails the run.

**Test commands**

- **FR-012** Let the agent run only the task's test command, as a fixed argument list with no shell, a minimal environment, a time limit, and an output limit.
- **FR-013** Block the network during tests when the runner has a guard. Otherwise refuse to run unless the task file says `network = "unguarded"`, and show that in the trace and the final report.
- **FR-014** Before calling the model, run the existing suite on the unchanged copy when the task names one. Stop as `environment_error` if it cannot start or runs no tests. Treat zero tests as a failure in every later run too.

**Outcome**

- **FR-015** Report exactly one outcome:

  | Outcome | Meaning |
  |---|---|
  | `passed` | The acceptance check passed, no existing test newly fails, and the boundary held |
  | `unverified` | The task's tests passed and the boundary held, but there is no acceptance check |
  | `failed` | Tests or the acceptance check failed, an existing test newly fails, no file was changed, or the boundary was broken |
  | `environment_error` | The repository's tests, the model, or preparation did not work |

- **FR-016** Run acceptance checks in a fresh copy that holds only the agent's allowed changes. Never show the checks to the agent, and refuse acceptance files that sit inside the target repository.
- **FR-017** Produce a patch that `git apply` accepts at the pinned commit. Never commit, push, publish, or deploy.
- **FR-018** Offer Jest-only and JavaScript-only helpers (missing-module hints, read-what-you-import, `check_tests`, and the isolation check) only where they work. If a preset asks for one that does not apply, turn it off and record that.

**Search ([issue #4](https://github.com/anthonyv449/local-agent-harness/issues/4))**

- **FR-019** Split `committed_sources.py` into three parts: the snapshot boundary, general search, and a stack profile. The website's request, route, repository, and store rules become the first profile, with spec 003 behavior unchanged.
- **FR-020** Offer general search in coding tasks, over the current text of the run's readable and writable files. It must find definitions in JavaScript, TypeScript, Python, and C# without a profile.
- **FR-021** Keep the starting prompt small. When a task allows more files than fit in a short list, give the agent the patterns and the search tool instead of every path.

**Evidence**

- **FR-022** Record the task ID, a hash of the task file, the commit, file counts, runner, network status, model identity, limits, outcome, and timing. As in spec 004, do not store task text, file contents, test output, or model text.
- **FR-023** Use only approved local models through the existing loopback connection.

**Tool interface**

- **FR-024** Put the coding and search tools behind one interface: the toolset lists its schemas, runs a call by name, and returns a result. Each toolset keeps its own permission checks and state. The loop keeps the conversation, budgets, deadlines, trace, and saved messages.
- **FR-025** Turn an unexpected tool error into a result the agent can see. Record only the error's type, because its message can hold file contents. Stop after two in a row as `environment_error`. Never rerun such a run automatically.

### Key Entities

- **Task file** The operator's description of one task and the only source of its permissions.
- **Base copy** A prepared copy of one repository at one commit with one set of preparation settings.
- **Runner** How a test command is started, guarded from the network, and read for results.
- **Stack profile** Optional search rules for one kind of project.
- **Acceptance check** Operator-held tests or a grader that the agent never sees.

## Success Criteria

- **SC-001** Both spec 004 tasks run from task files. Offline tests show they load to the same definitions, and three live runs per task with `isolated`, scored by the existing hidden graders, stay in line with spec 004's results: Books passes on the real store 3 of 3, and Resume passes at least 2 of 3.
- **SC-002** One task on a second repository, in a different language, runs from start to finish with only a new task file. Its three runs are recorded whether they succeed or fail.
- **SC-003** Offline tests cover every refusal in User Story 2 and every outcome in FR-015.
- **SC-004** Every existing spec 003 search test still passes after the split, and the general search tests pass in JavaScript, TypeScript, Python, and C# with no profile loaded.
- **SC-005** In every live run the owner's checkout is unchanged, and any patch produced passes `git apply --check` at the pinned commit.

SC-002 measures whether the harness works on a new repository, not whether the model solves the task. A `failed` outcome with a sound run still meets it.

- **SC-006** Moving the coding tools behind the interface changes nothing the model sees in scripted runs, and a toolset unrelated to code completes a run with no change to the loop.

## Decisions

Decisions 1 to 8 were accepted by the owner on 2026-12-22, and decisions 9 and 10 on 2026-12-31. Decisions 1 to 3 shape the build the most.

| # | Question | Decision | Why, and what it costs |
|---|---|---|---|
| 1 | What happens when the harness cannot block a test tool's network? | Refuse by default. Allow it only when the task file says `network = "unguarded"`. | Tests run code the agent wrote. Jest has a guard and `dotnet test` does not. Blocking every tool needs containers or administrator firewall rules, which is a feature of its own. |
| 2 | What counts as a pass when there is no hidden grader? | Report `unverified`, and keep `passed` for tasks with an acceptance check. | It keeps results honest. The cost is that quick tasks never show `passed`. |
| 3 | Which second repository proves this works? | `personal-website-api`, with a task to add xUnit tests for `SearchBooksLogic`. | It uses another language and test tool, and it is already in this project. It needs decision 1's opt-in. |
| 4 | Which test tools come first? | Jest, plus a general command that writes a JUnit XML or TRX report. | Reports show whether any tests ran, which an exit code does not. Tools with neither report must wait. |
| 5 | Where do task files live? | In this repository under `tasks/`, or any path outside the target repository. | It keeps the harness separate from its targets, as the constitution requires. Task files for private repositories can stay outside Git. |
| 6 | Must a task file name a commit? | No, but `prepare` always records one. Benchmark tasks must name it. | Everyday use stays easy and comparisons stay pinned. |
| 7 | How much of issue #4 belongs here? | The split and general search. No new stack profiles. | Coding tasks need to find code, not trace routes. Write a second profile when a tracing task needs one. |
| 8 | What is the command called? | `python -m agent_harness.coding`, also installed as `agent-harness-code`. | `agent-harness` already treats its first argument as a fixture question, so a subcommand there would be ambiguous. |
| 9 | Do tools move out of the loop now? | Yes, for coding and search tools. | New tools stop growing the loop, a tool crash no longer ends the run, and other agents can reuse the loop. Fixture and tracing tools stay where they are, because specs 001–003 are finished and depend on their exact behavior. |
| 10 | Should runs copy tracked secrets? | No. Omit recognized secret files by default and report a count. | Tests should not find them in their working directory. This does not isolate the process from the rest of the computer. |

## Scope

One task at a time on one local Git checkout, with approved local models.

Out of scope: cloud models, cloning from a URL, operating-system sandboxing, new stack profiles, automatic task writing, tasks that span repositories, submodules and Git LFS, letting the agent install packages, and applying or publishing the result.

## Assumptions

- The operator trusts the repository enough to run its install and test commands by hand. The harness limits the agent. It does not make a hostile repository safe to run.
- The Jest guard is not operating-system isolation, as spec 004 recorded. Agent-written tests run with the operator's file access, so the checkout comparison detects a change there but does not prevent one.
- `qwen3-coder:30b` with the `isolated` preset stays the starting point. Its results come from Jest tasks and may not carry over to other languages.
- A full build must warm the NuGet cache for the API. A clean clone passed with local package sources only; see the [Windows check](research.md#8-net-on-windows). This is not proof that every process ran offline.
- The `harness-comparison` branch and the fix for [issue #6](https://github.com/anthonyv449/local-agent-harness/issues/6) land separately. Implementation starts from `main` after them and keeps `TASKS` importable from `coding_tasks.py`, which the comparison tools use.
- Runs save their conversation as [spec 006](https://github.com/anthonyv449/local-agent-harness/pull/10) describes. FR-022 limits the trace, not the saved session.
- No further constitution change is needed. Principle III applies as written: operator-approved inputs, isolated copies, local inference, and explicit approval to publish.

## Evidence history

- [Spec 004 result](../004-website-coding-task/spec.md#result) and [limits, models and test checks](../../docs/experiments/coding-limits-and-models.md): the boundary, presets, and results this spec starts from.
- [Issue #5](https://github.com/anthonyv449/local-agent-harness/issues/5) and `docs/experiments/harness-comparison.md` on the `harness-comparison` branch: the source of the check before the model starts, the zero-tests rule, and the small-prompt requirement. In that comparison, Codex could run its tests in only one of six runs because its sandbox blocked Jest.
- [Issue #4](https://github.com/anthonyv449/local-agent-harness/issues/4): the search split.
