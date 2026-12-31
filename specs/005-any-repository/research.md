# Research — Coding tasks on any repository

"Tested" means a throwaway script ran it on Linux on 2026-12-31 unless stated otherwise. Section 8 records the Windows check.

## 1. Tools behind `execute`

**Decision** A toolset has four methods: `schemas`, `instructions`, `execute`, and `before_answer`. See [contracts/toolset.md](contracts/toolset.md).

**Why not only `execute(name, args) → string`?** That is the shape in Anthropic's [managed agents article](https://www.anthropic.com/research/managed-agents), but this loop needs more than text. It counts refusals differently from successes and writes sizes and counts to the trace. The coding tools also remind the agent to run its tests before it answers. A small result object and one extra method cover both.

**Tested** The coding branches were moved into a toolset on a copy of `main` with #8 and #10 merged:

| Check | Result |
|---|---|
| 4,000 random scripted runs, old loop against new | Identical messages, tool schemas, traces, answers, and errors |
| Existing tests | 164 of 165 gave the same result. The other expects a tool crash to end the run, which FR-025 changes. |
| Size of `run()` | 681 lines to about 560 |
| A test runner that raises `OSError` | Before: the run ended with no `finish` event. After: the model was told, and the run continued. |
| Two crashes in a row | The run stopped as `tool_crashed` |
| A toy light-switch toolset | Completed a run, including one refused call, with no change to the loop |

The random runs first exposed two trace differences in the draft: a missing `not_tried` count, and disabled tools logged as `unknown`. Keep the comparison as a test while the move is made.

**Compatibility** Move the code first and keep `run()`'s 11 coding parameters as a thin adapter, so existing tests check the move unchanged. Then switch callers to `toolsets=` and remove them.

**Rejected** Moving the fixture and tracing tools too. Tracing tools refund budget, narrow the next turn, and trigger recovery turns inside the loop. Moving them would risk spec 003's recorded behavior for no current use.

## 2. Changed files and the patch

**Decision** Let Git compare the run copy with the base commit, using the base's repository and the copy as the work tree. Use a temporary index and a temporary object folder, and exclude linked folders and left-out secret files by path.

**Tested** The patch for a changed file with no final newline plus a new file passed `git apply --check` in a fresh clone and gave identical bytes. Ignored `__pycache__` files were listed separately from real changes, and an unexpected change to another file was caught.

Two traps found:

- Without a temporary object folder, `git add -N` writes an object into the base repository.
- A linked `node_modules` is reported as a new file, because the ignore rule `node_modules/` matches only real folders. Junctions on Windows still need checking.

**Windows, 2026-12-31.** Phase 3 keeps a disposable index and object folder, skips linked folders while walking the copy, and reads ignore rules from the pinned `.gitignore` files. New base clones copy the owner's `core.autocrlf`. Offline tests changed an existing file and added a new one, then ran `git apply --check` with `core.autocrlf` true and false. Both settings accepted the patch after a clean checkout. The compare left the base object count and status unchanged.

**Rejected** Fixing the current `difflib` diff. It would mean rebuilding Git's rules for newlines, ignored files, and new files.

## 3. Test reports

**Decision** Read JUnit XML and TRX with `xml.etree`. Take totals, failures, skips, and failed test names. Treat a missing or malformed report, or zero tests, as a failed run. Refuse reports over 5 MB or with a `DOCTYPE`, because agent-written tests can influence them.

**Tested** A pytest JUnit report gave the right totals and failed names. A run with no tests reported `tests="0"`. TRX is untested until the .NET check supplies a real one.

## 4. Base copies

**Decision** Name each base by the first 12 characters of a SHA-256 over the checkout's resolved path, commit, preparation commands, and linked folders. Four places outside `workspace.py` build the old path by hand, two of them in #9. Replace them with one function.

## 5. Finding definitions

**Decision** One line pattern per language family, chosen by file extension, ranks definitions first. Other files fall back to plain text search.

**Tested**

- **Python** All 176 functions and classes in this repository's `src` and `benchmarks` were found with no false matches, checked against Python's own parser.
- **C#** Nine names in `personal-website-api` returned their definitions, including `SearchBooksLogic`, `BuildWhereClause`, and all 14 `Execute` methods.
- **JavaScript and TypeScript** Eight names in one short sample. This is the weakest evidence, so phase 5 needs real files.

**Rejected** Parser libraries such as tree-sitter. They add a dependency for something line patterns handle so far.

## 6. Reading committed files

**Decision** Read files with one `git cat-file --batch` process.

**Tested** 58 C# files took 2.1 seconds with the current two processes per file and 0.02 seconds in one batch.

## 7. Jest in other repositories

`jest_config` (`commands.py`, lines 65–75) assumes a `jest.config.js` at the root. Add an optional `config` path to the task file, and stop with a clear message when none exists. Settings kept only in `package.json` are not supported at first.

## 8. .NET on Windows

2026-12-31, .NET SDK 8.0.407, `personal-website-api` at `e5ab641ca461aff4d019f3d967abd5f69d4da85b`. All commands ran in disposable clones. No network adapter was disabled.

1. `dotnet restore personal-website-api.Tests` succeeded in the base. A fresh clone with `dotnet test personal-website-api.Tests --no-restore` failed with NETSDK1004 (no `obj/project.assets.json`).
2. With `RestoreSources` set to the local NuGet package cache and `NuGetAudit=false`, `dotnet test` failed in the generated Azure Functions `WorkerExtensions` project (NU1101/NU1102). The initial restore had not downloaded those packages. Retrying online in the partially built tree hit a missing `extensions.json` (MSB4018).
3. A clean clone using normal package sources passed 23/23. A further clean clone with only the now-warm local package cache also passed 23/23. Both accepted an absolute `trx;LogFileName=...` outside the checkout. A [sanitized TRX](../../tests/dotnet-passed.trx) retains anonymous outcomes and counters, not names, paths or output.

**Decision for phase 4:** warm the cache with a full build during preparation. Do not use `--no-restore` on a fresh copy. Keep the explicit `unguarded` network designation. Local package sources constrain NuGet, not the whole process; the fully disconnected check remains outstanding.
