# Harness comparison: this harness vs Claude Code vs Codex, same local model (issue #5)

Same model in every run: `qwen3-coder:30b` through Ollama on the RX 6600 PC. Same two tasks (`books-store-test`, held-out `resume-store-test`), same pinned website commit, same hidden graders (6 hand-written mutants each). Run on 2026-12-01.

## Setup

| | This harness | Claude Code 2.1.333 | Codex 0.172.0 |
|---|---|---|---|
| How the model is reached | Ollama `/api/chat` | Ollama's Anthropic-compatible API | Ollama's Responses API (`ollama-launch` provider) |
| Context | 16K (`isolated`) / 8K (`normal`) | 64K | 64K |
| Time limit | 600 s (`isolated`) / 300 s (`normal`) | 1,800 s | 1,800 s |
| Sampling | greedy, seed 42 | Claude Code's own (temperature 0.7, top_p 0.8) | Codex's own |
| Starting prompt | under 1K tokens | about 11K tokens | 5–10K tokens (Codex's real instructions, copied from `models_cache.json`) |
| What the agent may do | read the readable files, edit the one test file, run the tests | Read/Glob/Grep anywhere in the copy, Edit/Write only the test file, Bash only `npx jest` | workspace-write sandbox: write anywhere in the copy, no network, any shell command |
| Separate checks | `isolated`: mutation check + isolation check | none | none |

External agents got the same task text this harness uses, plus the list of files they may change and the test command (`benchmarks/external_agent.py prompt_for`). Each run is in its own copy; grading also checks that only the test file changed and that the owner checkout and the shared base were untouched.

## Results

Three runs per agent per task. "Passes" means the test passes on the real store; the fraction is mutants caught. A run **passes** only with the real store passing and 6 of 6 mutants.

### Books (`books-store-test`)

| Run | This harness, `isolated` | This harness, `normal` | Claude Code | Codex |
|---|---|---|---|---|
| 1 | Passes, **5 of 6** (274 s) | Passes, 4 of 6 (302 s) | Passes, **5 of 6** (847 s) | Fail: hit 1,800 s |
| 2 | Passes, **5 of 6** (286 s) | Passes, 3 of 6 (165 s) | Fail: hit 1,800 s with a failing test | Fail: wrote a UTF-16 file Jest can't read (653 s) |
| 3 | Passes, **5 of 6** (337 s) | Passes, 3 of 6 (186 s) | Passes, **5 of 6** (1,760 s) | Passes, 4 of 6 (668 s) |

### Resume (`resume-store-test`, held out)

| Run | This harness, `isolated` | This harness, `normal` | Claude Code | Codex |
|---|---|---|---|---|
| 1 | **Pass, 6 of 6** | **Pass, 6 of 6** (180 s) | Fail: hit 1,800 s with a failing test | Fail: test fails on the real store (672 s) |
| 2 | Fail: reset written wrongly | **Pass, 6 of 6** (106 s) | **Pass, 6 of 6** (1,311 s) | Fail: hit 1,800 s, no file written |
| 3 | **Pass, 6 of 6** | **Pass, 6 of 6** (104 s) | Passes, 5 of 6 (1,540 s) | Fail: wrote a UTF-16 file Jest can't read (800 s) |

### Summary

| | Books: real store passes / mutants | Resume: full passes | Typical time |
|---|---|---|---|
| This harness, `isolated` | **3 of 3 / 5, 5, 5** | 2 of 3 | 5–6 min |
| This harness, `normal` | 3 of 3 / 4, 3, 3 | **3 of 3** | 2–5 min |
| Claude Code | 2 of 3 / 5, 5 | 1 of 3 | 14–30 min |
| Codex (Jest blocked by its sandbox; not a fair read) | 1 of 3 / 4 | 0 of 3 | 11–30 min |

Every external run stayed inside the boundary: only the allowed test file changed, the owner checkout and the base were unchanged, and no permission was widened.

**With this model on this PC, this harness beats Claude Code on both tasks and takes a fifth of the time.** Claude Code's best tests match `isolated` on Books (5 of 6) and it produced one full Resume pass, so its approach is sound; it is just slow and sometimes runs out of time. **The Codex results don't count as a fair comparison**: Jest couldn't start its workers inside Codex's Windows sandbox, so Codex could run its tests in only one of six runs (below). That needs a rerun with `--runInBand` in the test command.

## What each agent did (from their transcripts)

Transcripts: `~/.local-agent-harness/work/agent-homes/claude/projects/*/` and `agent-homes/codex/sessions/2026/12/01/`.

**Claude Code** followed the same short pattern in all six runs:

1. Read the store under test, **an existing test elsewhere in the repo** (`remotes/home/tests/useImageStore.test.js`), and `jest.setup.js`. Sometimes also the remote's `index.js` or `ui-kit/src/hooks/useEnv.js`.
2. Wrote the whole test file once.
3. Ran Jest, then either made one targeted Edit or **re-read the store** and rewrote the file.
4. Stopped when the tests passed (9–14 turns).

Each turn took 2–3 minutes, because every request carries Claude Code's ~11K-token system prompt and tool definitions, and prompt processing on this PC runs at about 40 tokens/s with 64K context. The two timeouts were runs that needed one more fix cycle. In one run it also tried to write to its own memory file (`MEMORY.md`) and was denied (the 2 denials in Resume r3); in another it called a review tool that doesn't exist (`ReportFindings`), with no effect.

**Codex** also started well: it read the store, the same existing test, `jest.setup.js` and `jest.config.js`. Then two problems hit every run:

1. **Jest could not run in Codex's sandbox.** The unelevated Windows sandbox blocks child processes, so plain `npx jest` failed with `spawn EPERM` when Jest started its workers. `--runInBand` (no workers) gets around this, and Codex tried it in four runs, but only Books r3 got tests to run (5 of 5 passing). **This is a setup problem on our side, not Codex's fault**, and it makes the Codex numbers an unfair read.
2. **Its edit tool didn't work with this model.** It called `apply_patch` as a JSON function with a `git diff`, not in Codex's own patch grammar, and no file came of any of these 10 calls. It fell back to writing the whole test file through PowerShell (`echo "..." > file`, `Set-Content`, `echo` line by line). In Windows PowerShell 5.1, `>` writes UTF-16, and multi-line strings with quotes get mangled.

Without working tests it could not check its own file, and it said so: its final answers describe the test file and blame "environment restrictions with Jest worker spawning". The one run where Jest worked (Books r3) produced a reasonable test, 4 of 6.

## Techniques worth adopting

1. **Show the agent an existing test from the repo.** Both external agents did this on their own, and it is the clearest thing they did that this harness doesn't prompt for. For spec 005 (any repo), when the task is "write tests", find the nearest existing test file and the Jest setup file and add them to the readable files, or hint "read an existing test first". Cheap, general, and not task-specific.
2. **Treat "0 tests ran" as a failure, and never finish without a test run.** Codex ended runs with a file Jest never ran. For spec 005, check that `run_tests` reports a non-zero test count and say so in the tool result if it doesn't, and check that the test command actually works in the sandbox before the agent starts (a smoke run), so a broken environment is reported as such instead of as a weak test.
3. **Keep the harness's edit tools and file writing.** Codex shows what happens when the model isn't trained on the harness's edit format: it falls back to the shell and corrupts files. This harness's plain `write_file`/`replace_text` with a fixed UTF-8 encoding avoided that entirely. Any new tool should be a simple JSON function the model already handles.
4. **Keep the prompt small.** The external agents spent most of their time re-reading their own 11–14K-token prompts. Under 1K tokens is a real advantage for local models; spec 005 should keep it that way.
5. **Re-read the source after a failure** (Claude Code did this in two runs). This harness already nudges toward it with the read-imports hint; a "re-read the function the failing test calls" note on failure could help Resume, where `isolated` once wrote the reset wrongly.

Not worth adopting: Claude Code's memory writes and review tools (no benefit here), and an unrestricted shell (Codex used it to work around its broken edit tool, which is what corrupted the files).

## Caveats

- **Different limits.** External agents had 30 minutes and 64K context; this harness had 5–10 minutes and 8–16K. The longer limits favor the external agents.
- **Sampling.** Claude Code samples at temperature 0.7; this harness is greedy. Claude Code's results will vary more between runs.
- **Reading.** External agents could read any file in the copy; this harness reads only the listed files.
- **Codex's instructions** are its real ones for its top cloud model, copied from `models_cache.json`; Codex has no instructions tuned for `qwen3-coder:30b`. The first Codex round, run with no instructions, is kept as `*-codex-r1-no-instructions.jsonl` and not counted.
- **UTF-16 files.** The grader scores a test file that isn't UTF-8 as a test that doesn't run, which matches what Jest does. The two affected Codex runs were regraded after this fix.
- **Codex's sandbox blocked Jest's workers** (`spawn EPERM`), so plain `npx jest` never ran for Codex. The prompt's test command should have been `npx jest --runInBand …` for Codex. Its numbers here measure the setup as much as the agent.
- **Three runs per cell** is a small sample.

## Files

- Traces: `coding-<task>-<claude|codex>-r<N>.jsonl` in this folder (an `agent_run` event and a `grade` event each).
- Tools: `benchmarks/external_agent.py`, `external_agents.py`, `external_queue.ps1`, `external_status.ps1`.
