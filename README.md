# Local Agent Harness

A small Python agent that reads synthetic fixtures through a tool call and answers using local Ollama. The first feature is tracked under [Spec Kit](specs/001-fixture-agent/spec.md).

## Run on Windows

Use Python 3.12 and a running Ollama server on `127.0.0.1:11434`. Use a local-only Ollama configuration. For a dedicated Ollama session, set `OLLAMA_NO_CLOUD=1` in that process environment before starting it. The CLI checks the approved model digest against Ollama's local inventory before sending the task.

From this repository:

```powershell
$env:PYTHONPATH = 'src'
python -m agent_harness "What is the demo website release marker? The fixture ID is site-config."
python -m unittest discover -s tests -v
python benchmarks/fixture_baseline.py > fixture-baseline.jsonl
```

The model tag is `qwen3:4b-instruct-2507-q4_K_M`. If it is absent, download it with `ollama pull qwen3:4b-instruct-2507-q4_K_M` after authorizing the download. An optional editable install with `python -m pip install -e ".[dev]"` in a virtual environment adds the CLI entry point, pytest, and Ruff.

The CLI writes its answer to stdout and JSON events plus any terminal error to stderr. `--seconds` controls the run deadline. The model can request only `read_text("site-config")`, which reads `site-config.txt` in the operator-selected `--fixture-root` directory. Use synthetic files in a directory you control. The catalog assumes no concurrent untrusted writers.

## Read the loop

Start in [runtime.py](src/agent_harness/runtime.py) and follow one model turn through the dispatch block. [fixtures.py](src/agent_harness/fixtures.py) decides which files the tool may open. The benchmark runs both with and without the tool and logs correctness and placement without storing the fixture values.

## Require specific fixtures

Pass `--require-fixture` once per required fixture. The built-in catalog includes `site-config` and `support-config`.

```powershell
python -m agent_harness --require-fixture site-config --require-fixture support-config "Return the release marker and support code verbatim."
```

Each successful read satisfies its own ID. The harness requests the final answer with an empty tool list after every required ID has been read. If the model answers early, the run reports `required_fixtures_unread`. Omitting the flag uses the original loop.

## Discover approved fixtures

Use `--discover` to expose the catalog IDs to the model through `list_fixtures()`. Add `--skill fixture-evidence` to load the bundled guidance for selecting and reading fixtures.

```powershell
python -m agent_harness --discover --skill fixture-evidence "Find the release marker and support code and return both verbatim."
python benchmarks/fixture_discovery.py
```

See the [discovery benchmark](docs/experiments/fixture-discovery-v1.md) for measured tool selection and answer accuracy.

## Read-only repository benchmark

The repository pilot works against the approved committed snapshots. It does not inspect the working tree.

From this directory, substitute the two approved checkout paths:

```powershell
python benchmarks/website_read_only.py --frontend <frontend-path> --api <api-path> --task books --generation-cap 1024 --require-repository-reads --structured-read-recovery --intent-search --check-source-citations
```

Use `--task article` for the Article trace. With intent search enabled, `search_source` accepts an optional `intent` of `definition`, `usage`, `request`, or `handler`. It returns grouped candidate windows. Citation recovery checks the source lines the run actually opened. It can ask the model to choose a structured read or a refined search when evidence is missing, or request a tool-free citation repair when the source was already read.

Add `--candidate-reads` with `--intent-search` to select search windows by ID. In this mode `read_candidate` replaces the manual range tool. Read the suggested window with `{"candidate_id":"C1"}`, or request its immediate neighbor with `"window":"previous"` or `"window":"next"`. Candidate IDs are issued by search and scoped to the run. Only opened lines count toward citation validation.

Add `--constrain-candidates` to offer only issued IDs in the candidate-selection schema. If the model proposes an unknown ID, the harness rejects it and can try one structured reselection. If the requested window is already fully read, the tool points to the prior observation and suggests another candidate or an adjacent window.

Add `--match-first` to open a candidate's match window before either adjacent window. When the model requests an adjacent window first, the harness opens the match window and reports the redirect. A later request can open the adjacent window. Both calls count against the normal tool budget.

Add `--handler-intent-recovery` with constrained candidates and citation checks to test targeted recovery for an unread backend route. The model chooses a short search term. The harness applies handler intent and limits the follow-up read selection to newly returned windows containing a route declaration.

Add `--link-checklist` with citation checks to report, after each read that adds lines, which required links still lack source evidence. Only link labels are shown. Add `--window-lead N` with intent search to show N lines (3 to 10, default 3) before each search hit. See [trace coverage](docs/experiments/website-trace-coverage.md) for measured effects. Both options are opt-in.

Spec 003 adds more opt-in benchmark flags: `--shared-allowlist` (one file list for every task), `--trace-out FILE` (UTF-8 trace), `--seconds S` (run deadline, default 120), `--tool-budget N`, `--recovery-budget N` with `--recover-missing-links`, `--claim-links` (model-claimed links, with no grader-assisted feedback), and `--answer-retries N`. Held-out tasks `article-viewed` and `writings-list` and the `no-backend` control run only with `--shared-allowlist`. See the [spec 003 tasks](specs/003-website-trace/tasks.md) and the experiment notes it links.

## Spec 003 result

Run the spec 003 configuration with one option. It needs `qwen3:8b` in the local Ollama inventory.

```powershell
$env:PYTHONPATH = 'src'
python benchmarks/website_read_only.py --frontend <website checkout> --api <api checkout> --preset spec003 --task books --trace-out books.jsonl
```

Tasks are `books`, `article`, `writings-list`, `article-viewed`, and `no-backend`. See [benchmark options](docs/benchmark-options.md) for every option, including archived ones. Options given after the preset override it, for example `--seconds 120`. The [held-out checkpoint](docs/experiments/website-trace-checkpoint.md) records what this configuration passes and where it fails.

## Coding tasks (spec 004)

The agent writes and runs tests on the personal website in a harness-owned working copy under `~/.local-agent-harness/work` (override with `LAH_WORK_ROOT`), never in your checkouts. A base copy is prepared per checkout, pinned commit and preparation settings. Each run copies tracked files except recognized secrets and links `node_modules` to the base. The agent may read only the task's readable files, write only its allowlisted test file, and run only the task's fixed Jest command, which loads a network guard. Your checkout is compared before and after every run. Nothing is committed or pushed.

Prepare the base copy once, then run a task:

```powershell
$env:PYTHONPATH = 'src;benchmarks'
python benchmarks/coding_task.py prepare --website <website checkout> --task books-store-test
python benchmarks/coding_task.py run --website <website checkout> --task books-store-test --preset isolated --keep --trace-out run.jsonl
```

Tasks are `books-store-test` and the held-out `resume-store-test`. A hidden grader checks that the agent's test passes on the real store, leaves the other suites as they were, and fails on six hand-written mutants of the store. The diff and the agent's answer print for review.

Presets (all can be overridden by later options):

| Preset | Model | What it adds |
|---|---|---|
| `normal` | qwen3:8b (pass `--model qwen3-coder:30b`) | Text edits, missing-module hints, read-what-you-import, edit limit; 300 s run |
| `isolated` | qwen3-coder:30b | `normal` rules + mutation check (`check_tests`) + isolation check + unattended safeguards; 600 s run, 300 s per reply |
| `auto`, `checked`, `patient` | | Earlier experiments, kept for comparison |

Spec 004 result with qwen3-coder:30b, three runs each: `isolated` wrote the strongest tests (Books passed with 5 of 6 mutants caught every time; the held-out Resume task passed 2 of 3), and `normal` was the most reliable on the simpler held-out task (3 of 3). These runs predate the `check_tests` rule that leaves out one object property at a time ([issue #6](https://github.com/anthonyv449/local-agent-harness/issues/6)). See [the comparison](docs/experiments/coding-limits-and-models.md) and [the spec 005 reruns](docs/experiments/passing-test-checkpoint.md).

Add `--keep-last-passing` to `run` to recover from a later failing or untested edit. The harness keeps the last file that passed the full task's Jest command in this attempt, restores it before grading if needed, and reports `checkpoint_restored` in the grade. The original model outcome, including a timeout, stays visible. No preset enables this automatically. This protects a passing test run, not a particular mutation score: the hidden grader sees only the selected file.

`--unattended` keeps the PC awake for the run, starts Ollama if it is down, allows a cold model load, and retries only infrastructure failures. `benchmarks/run_matrix.ps1` runs several in a row, `benchmarks/matrix_status.ps1` shows progress, and `benchmarks/mutation_probe.py` runs either test check on a test file by hand.

### Compare with Claude Code and Codex

`benchmarks/external_agent.py run` gives the same task to Claude Code or Codex on the local Ollama model and grades the result with the same hidden grader. `benchmarks/external_queue.ps1` runs several in a row. See [the harness comparison](docs/experiments/harness-comparison.md) for results and setup. Its Codex scores are not comparable until Codex is rerun with the fixed setup; the note lists the steps.

The Jest integration tests run when `LAH_WEBSITE` is set:

```powershell
$env:PYTHONPATH = 'src;benchmarks'; $env:LAH_WEBSITE = '<website checkout>'
python -m unittest discover -s tests
```

## Jest tasks from TOML (spec 005)

Start from [Books](tasks/books-store-test.toml) or [Resume](tasks/resume-store-test.toml). Keep the task file outside the target checkout. Review its commands before running `prepare`: they run as you in a local clone. Re-run `prepare` once after upgrading from the old commit-only base cache, and again after this phase if an existing base was checked out with a different `core.autocrlf` than the owner.

```powershell
$env:PYTHONPATH = 'src'
python -m agent_harness.coding prepare --repo <website-checkout> --task tasks/books-store-test.toml
python -m agent_harness.coding run --repo <website-checkout> --task tasks/books-store-test.toml --preset isolated --keep-last-passing --trace-out books.jsonl --patch-out books.patch
```

An install also provides `agent-harness-code`. Without `commit`, `prepare` pins the checkout's current HEAD for that task file; `run` reuses it even if HEAD moves. Edits to an unpinned task require a new `prepare`. Runs use only the dependency folders listed in `prepare.link`. For Jest, include `node_modules`, a local Jest install and a tracked config (default `jest.config.js`). The grade reports how many common secret files were omitted. This is not an OS sandbox.

`files.read` may use patterns: `*` stays in one folder and `**` crosses folders. Those patterns are resolved to a fixed list at the pinned commit. Binary files, files over 1 MiB, and files that are not UTF-8 are skipped and counted. `files.write` stays exact. `.git`, linked dependency folders, and common secret names are refused even when a pattern matches. An edit is limited by the size of the change (16 KiB), not the whole file, and a file may not grow past 1 MiB. When many files match, the starting prompt names the patterns instead of every path. Search is a later phase.

The changed-file check and the exported patch come from Git, using a temporary index so the base copy is not written. New files covered by the pinned commit's `.gitignore` are counted and ignored. Any other change outside the write list fails the run and withholds the patch. `git apply --check books.patch` should succeed at the pinned commit. The general command still uses guarded Jest only. Passing the task's own tests is `unverified` (exit 3), not independent acceptance. Use `benchmarks/coding_task.py` above for the pinned tasks' **hidden mutation scores**. Both commands share task definitions and run settings. Non-Jest runners and custom acceptance files are later phases.

## Tools (spec 005)

The coding tools sit behind the interface in [tools.py](src/agent_harness/tools.py): a toolset lists its schemas, runs a call with `execute(name, args)`, and says what is left to do before the agent answers. The loop in `runtime.py` takes any number of them through `toolsets=`, so a new kind of tool needs no change to the loop. The fixture and tracing tools are still inside it.

If a tool breaks, the agent is told and can carry on. Two breaks in a row end the run as `tool_crashed`. The trace records only the error's type. The full error goes to stderr and the saved session.

## Saved sessions (spec 006)

Each coding run saves its full conversation, final diff, outcome, and grade to a private SQLite database at `~/.local-agent-harness/sessions.db`. Messages are saved as they happen, so a run that crashes or is killed keeps everything up to that point. Resuming a run from a saved session is not built yet.

```powershell
$env:PYTHONPATH = 'src'
python -m agent_harness.sessions list
python -m agent_harness.sessions show <id>
python -m agent_harness.sessions export <id>
python -m agent_harness.sessions delete <id>
```

An ID can be shortened to its first few characters. `export` prints JSON Lines, and `path` prints where the database is. Set `LAH_SESSIONS_DB` to keep it elsewhere; a path inside any Git repository is refused. Pass `--no-save-session` to a run to save nothing. Traces are unchanged and still hold no prompts, file contents, or model text.
