# Quickstart — Read-only website trace

## Prerequisites

- Python 3.12 and Ollama running on `127.0.0.1:11434` with `qwen3:4b-instruct-2507-q4_K_M`.
- Local checkouts of the website and API that contain the pinned commits. Working-tree changes do not matter, because only commits are read.

From the harness directory:

```powershell
$env:PYTHONPATH = 'src'
python -m unittest discover -s tests
```

All tests must pass before any live run.

## Route-enumeration configuration

Most comparisons start from this flag set, saved here as `$base`:

```powershell
$base = '--frontend','<website checkout>','--api','<api checkout>','--generation-cap','1024','--warm-up',
  '--require-repository-reads','--structured-read-recovery','--intent-search','--check-source-citations',
  '--candidate-reads','--constrain-candidates','--match-first','--handler-intent-recovery',
  '--handler-query','task-keyword','--enumerate-routes'
```

## Validation by phase

| Phase | Run | Expected |
|---|---|---|
| 1. Shared allowlist | `$base --shared-allowlist --task books`, then `article` | New baseline traces recorded. Coverage may fall below the pilot's. |
| 2. Lock held-out tasks | Offline tests only. Expected lines are in [research.md](research.md#held-out-tasks). | Tests confirm the held-out answers exist and are not used by default runs. |
| 3. Budget test | `$base --shared-allowlist --link-checklist --tool-budget 12` | Shows whether the checklist's losses came from running out of calls. |
| 4. Reserved recovery | `$base --shared-allowlist --tool-budget 9 --recovery-budget 3 --recover-missing-links` | Recovery events appear, and route recovery runs even when exploration used its calls. |
| 5. Link claims | Phase 4 flags plus `--claim-links` | Claim events show accepted and rejected claims. The answer-only turn follows three accepted claims. |
| 6. Window edges | Best configuration plus `--window-lead 6 --window-trail 6` | Compared on tuning tasks only. Held-out tasks wait for the checkpoint. |
| 7. Checkpoint | Best configuration on all five tasks, twice | SC-001 is met when Books, Article, and article-viewed each have three verified links without grader assistance. SC-004 is met when the repeat run matches. |

Write each comparison to `docs/experiments/` with its raw traces, record failures as well as successes, and link the note from the spec's evidence history.
