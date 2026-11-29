# Contract — Website benchmark CLI

Run from the harness directory with `PYTHONPATH=src`:

```powershell
python benchmarks/website_read_only.py --frontend <website checkout> --api <api checkout> --task <id> [options]
```

## Existing options

`--generation-cap`, `--warm-up`, `--require-repository-reads`, `--structured-read-recovery`, `--rank-search-hits`, `--intent-search`, `--check-source-citations`, `--candidate-reads`, `--constrain-candidates`, `--match-first`, `--handler-intent-recovery`, `--handler-query`, `--enumerate-routes`, `--link-checklist`, `--window-lead`, `--focus-read-after-search`, `--evidence-control`.

## New options

| Option | Requires | Effect |
|---|---|---|
| `--task {books,article,article-viewed,writings-list,no-backend}` | — | Held-out and control IDs added |
| `--shared-allowlist` | — | Use the shared allowlist for every task. Becomes the default once Phase 1 baselines are recorded. |
| `--tool-budget N` | — | Total tool calls. Default 8. |
| `--recovery-budget N` | `--check-source-citations` | Calls reserved for harness-started recovery. Default 0. |
| `--recover-missing-links` | `--recovery-budget` ≥ 1 | Start the targeted search for each unaccepted link when exploration ends |
| `--claim-links` | `--check-source-citations` | Enable link claims and the answer-only switch |
| `--window-trail N` | `--intent-search` | Lines after a search hit, 3 to 10. Default 5. |
| `--seconds S` | — | Run deadline in seconds, 1 to 900. Default 120. |

`--link-checklist` stays available and is labeled grader-assisted in the trace. It cannot be combined with `--claim-links`.

## Exit codes and output

Exit 0 when every check passes, 1 otherwise, including setup failures. The trace goes to stdout as JSON Lines. The answer goes to stderr for manual review. In Windows PowerShell 5.1, write traces with `Out-File -Encoding utf8` or convert before committing.
