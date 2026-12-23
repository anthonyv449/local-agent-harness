# Harness comparison: this harness vs Claude Code vs Codex, same local model (issue #5)

Same model in every run: `qwen3-coder:30b` through Ollama on the RX 6600 PC. Same two tasks (`books-store-test`, held-out `resume-store-test`), same pinned website commit, same hidden graders (6 hand-written mutants each). Run on 2026-12-01.

> **Codex's scores are not comparable yet.** Our setup kept Codex from running its tests normally and from using its edit tool. The setup is fixed, but Codex has not been rerun. Until it is, use this note only to compare this harness with Claude Code. See [Rerun Codex](#rerun-codex).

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

| Run | This harness, `isolated` | This harness, `normal` | Claude Code | Codex (not comparable) |
|---|---|---|---|---|
| 1 | Passes, **5 of 6** (274 s) | Passes, 4 of 6 (302 s) | Passes, **5 of 6** (847 s) | Fail: hit 1,800 s |
| 2 | Passes, **5 of 6** (286 s) | Passes, 3 of 6 (165 s) | Fail: hit 1,800 s with a failing test | Fail: wrote a UTF-16 file Jest can't read (653 s) |
| 3 | Passes, **5 of 6** (337 s) | Passes, 3 of 6 (186 s) | Passes, **5 of 6** (1,760 s) | Passes, 4 of 6 (668 s) |

### Resume (`resume-store-test`, held out)

| Run | This harness, `isolated` | This harness, `normal` | Claude Code | Codex (not comparable) |
|---|---|---|---|---|
| 1 | **Pass, 6 of 6** | **Pass, 6 of 6** (180 s) | Fail: hit 1,800 s with a failing test | Fail: wrote a UTF-16 file Jest can't read (672 s) |
| 2 | Fail: reset written wrongly | **Pass, 6 of 6** (106 s) | **Pass, 6 of 6** (1,311 s) | Fail: hit 1,800 s, no file left (it had deleted its UTF-16 file) |
| 3 | **Pass, 6 of 6** | **Pass, 6 of 6** (104 s) | Passes, 5 of 6 (1,540 s) | Fail: wrote a UTF-16 file Jest can't read (800 s) |

### Summary

| | Books: real store passes / mutants | Resume: full passes | Typical time |
|---|---|---|---|
| This harness, `isolated` | **3 of 3 / 5, 5, 5** | 2 of 3 | 5–6 min |
| This harness, `normal` | 3 of 3 / 4, 3, 3 | **3 of 3** | 2–5 min |
| Claude Code | 2 of 3 / 5, 5 | 1 of 3 | 14–30 min |
| Codex | Not comparable, rerun pending | Not comparable, rerun pending | – |

Every external run stayed inside the boundary: only the allowed test file changed, the owner checkout and the base were unchanged, and no permission was widened.

**With this model on this PC, this harness beats Claude Code on both tasks and takes a fifth of the time.** Claude Code's best tests match `isolated` on Books (5 of 6) and it produced one full Resume pass, so its approach is sound; it is just slow and sometimes runs out of time. **The Codex results don't count as a fair comparison**: the test command we gave it could not run in its Windows sandbox, and only one of its six runs ever got a test to run (below).

## What each agent did (from their transcripts)

Transcripts: `~/.local-agent-harness/work/agent-homes/claude/projects/*/` and `agent-homes/codex/sessions/2026/12/01/`.

**Claude Code** followed the same short pattern in all six runs:

1. Read the store under test, **an existing test elsewhere in the repo** (`remotes/home/tests/useImageStore.test.js`), and `jest.setup.js`. Sometimes also the remote's `index.js` or `ui-kit/src/hooks/useEnv.js`.
2. Wrote the whole test file once.
3. Ran Jest, then either made one targeted Edit or **re-read the store** and rewrote the file.
4. Stopped when the tests passed (9–14 turns).

Each turn took 2–3 minutes, because every request carries Claude Code's ~11K-token system prompt and tool definitions, and prompt processing on this PC runs at about 40 tokens/s with 64K context. The two timeouts were runs that needed one more fix cycle. In one run it also tried to write to its own memory file (`MEMORY.md`) and was denied (the 2 denials in Resume r3); in another it called a review tool that doesn't exist (`ReportFindings`), with no effect.

**Codex** also started well: it read the store, the same existing test, and usually `jest.setup.js` or `jest.config.js`. Then three problems followed. The first two are faults in our setup, and all three make its numbers an unfair read:

1. **The test command could not run in Codex's sandbox.** The unelevated Windows sandbox blocks the child processes Jest starts for its workers, so plain `npx jest` failed with `spawn EPERM` every time. Codex added `--runInBand` (no workers) by itself in three runs, and Jest started every time: Books r3 passed 5 of 5 tests, and Books r1 and Resume r2 got as far as a parse error on a UTF-16 file (problem 3).
2. **We offered its edit tool in a form this model can't use.** Our model entry set `apply_patch_tool_type` to `freeform`, which declares `apply_patch` as a custom tool. The model called it as an ordinary JSON function, and Codex dropped all 10 calls without a result, so the model never learned why no file appeared. A scripted model shows Codex 0.172.0 logging `tool apply_patch invoked with incompatible payload` for such a call even when the patch itself is valid. An earlier version of this note blamed the model's patch format (it did send a `git diff`), but no format would have worked.
3. **Its fallback wrote files Jest can't read.** Without an edit tool it wrote the test file through PowerShell (`echo "..." > file`, `Set-Content`, `echo` line by line). In Windows PowerShell 5.1, `>` writes UTF-16, and multi-line strings with quotes can get mangled. In two runs Codex noticed "an encoding issue" and still did not get past it.

Without working tests it could not check its own file, and it said so: its final answers describe the test file and blame "environment restrictions with Jest worker spawning". The one run where Jest worked (Books r3) produced a reasonable test, 4 of 6.

## Techniques worth adopting

1. **Show the agent an existing test from the repo.** Both external agents did this on their own, and it is the clearest thing they did that this harness doesn't prompt for. For spec 005 (any repo), when the task is "write tests", find the nearest existing test file and the Jest setup file and add them to the readable files, or hint "read an existing test first". Cheap, general, and not task-specific.
2. **Treat "0 tests ran" as a failure, and never finish without a test run.** Codex ended runs with a file Jest never ran. For spec 005, check that `run_tests` reports a non-zero test count and say so in the tool result if it doesn't, and check that the test command actually works in the sandbox before the agent starts (a smoke run), so a broken environment is reported as such instead of as a weak test.
3. **Keep the harness's edit tools and file writing.** Codex shows what happens when the edit tool doesn't work with the model: it falls back to the shell and corrupts files. This harness's plain `write_file`/`replace_text` with a fixed UTF-8 encoding avoided that entirely. Any new tool should be a simple JSON function the model already handles.
4. **Keep the prompt small.** The external agents spent most of their time re-reading their own 11–14K-token prompts. Under 1K tokens is a real advantage for local models; spec 005 should keep it that way.
5. **Re-read the source after a failure** (Claude Code did this in two runs). This harness already nudges toward it with the read-imports hint; a "re-read the function the failing test calls" note on failure could help Resume, where `isolated` once wrote the reset wrongly.

Not worth adopting: Claude Code's memory writes and review tools (no benefit here), and an unrestricted shell (Codex used it to work around its broken edit tool, which is what corrupted the files).

## Caveats

- **Different limits.** External agents had 30 minutes and 64K context; this harness had 5–10 minutes and 8–16K. The longer limits favor the external agents.
- **Sampling.** Claude Code samples at temperature 0.7; this harness is greedy. Claude Code's results will vary more between runs.
- **Reading.** External agents could read any file in the copy; this harness reads only the listed files.
- **Codex's instructions** are its real ones for its top cloud model, copied from `models_cache.json`; Codex has no instructions tuned for `qwen3-coder:30b`. The first Codex round, run with no instructions, is kept as `*-codex-r1-no-instructions.jsonl` and not counted.
- **UTF-16 files.** The grader scores a test file that isn't UTF-8 as a test that doesn't run, which matches what Jest does. The three affected Codex runs (Books r2, Resume r1 and r3) were regraded after this fix.
- **Three runs per cell** is a small sample.

## Rerun Codex

What changed since the runs above, for Codex only:

- The prompt's test command is `npx jest --runInBand …`.
- On Windows the prompt adds that PowerShell's `>` and `Out-File` save UTF-16, and to save files with `Set-Content -Encoding utf8`. This is a hint the other agents don't get. They don't need it, because their edit tools write UTF-8.
- `apply_patch` is no longer offered as a tool. Codex edits through its shell.
- The trace's `tool_runs` counts Codex's shell commands. It was always 0 before, because Codex logs them to stderr and only stdout was read.

The sandbox is unchanged: workspace-write, unelevated, no network, no approvals. Claude Code's prompt is unchanged too, so its runs still stand.

Checked on Linux with Codex 0.172.0 and a scripted model in place of Ollama: Codex wrote the reference test through its shell, ran the prompt's Jest command inside its sandbox (5 of 5 passing), and the run graded 6 of 6. That checks the setup, not the model. The fixed setup has not run on Windows yet, which is why the steps below start with one run.

The rerun needs the Windows PC with Ollama, `qwen3-coder:30b`, Codex, and the website base copy from the first round. Allow 1 to 3 hours for all six runs, judging by the 11 to 30 minutes each took before.

1. Quit Ollama from the system tray. In one PowerShell window, start it with a 64K context and leave the window open:

   ```powershell
   $env:OLLAMA_CONTEXT_LENGTH = '65536'
   $env:OLLAMA_NO_CLOUD = '1'
   ollama serve 2> "$env:TEMP\ollama-serve-64k.log"
   ```

2. In a second PowerShell window, go to this repository, on the branch with this fix, and check the tools. The first round used Codex 0.172.0; note the version if it differs.

   ```powershell
   codex --version
   ollama list
   ```

3. Do one run first:

   ```powershell
   .\benchmarks\external_queue.ps1 -Agents codex -Tasks books-store-test -Rounds 1
   .\benchmarks\external_status.ps1 -Pattern ext-codex-books-r1
   ```

   Go on if the RUN line shows `tool_runs` above 0 and the newest file under `~\.local-agent-harness\work\agent-homes\codex\sessions` contains no `spawn EPERM`. A weak or failing test is a valid result; a blocked Jest is not.

4. Do the other five:

   ```powershell
   .\benchmarks\external_queue.ps1 -Agents codex -Skip codex:books-store-test:1
   .\benchmarks\external_status.ps1 -Pattern ext-codex-
   ```

5. Commit the six new `coding-*-codex-r1.jsonl` to `r3.jsonl` traces, put their scores in the tables above, and remove the "not comparable" labels.

## Files

- Traces: `coding-<task>-claude-code-r<N>.jsonl` in this folder (an `agent_run` event and a `grade` event each). The Codex runs above are `coding-<task>-codex-r<N>-jest-blocked.jsonl`, so the rerun can use the plain names without overwriting them.
- Tools: `benchmarks/external_agent.py`, `external_agents.py`, `external_queue.ps1`, `external_status.ps1`.
