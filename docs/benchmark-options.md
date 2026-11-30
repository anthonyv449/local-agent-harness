# Website benchmark options

`benchmarks/website_read_only.py` options. Most runs need only `--frontend`, `--api`, `--task`, and `--preset spec003`. Grading lives in `benchmarks/website_grading.py`, and tasks and expected lines in `benchmarks/website_tasks.py`.

## Current

| Option | What it does | Introduced in |
|---|---|---|
| `--preset spec003` | The spec 003 result, all options below marked ✓ | [Held-out checkpoint](experiments/website-trace-checkpoint.md) |
| `--task` | `books`, `article`, `writings-list`, `article-viewed`, or `no-backend` | [Shared allowlist](experiments/website-shared-allowlist.md) |
| `--trace-out FILE` | Writes the trace as UTF-8 JSON Lines | [Shared allowlist](experiments/website-shared-allowlist.md) |
| `--model`, `--think` ✓ | Approved model by pinned digest, and the thinking setting for hybrid models | [Model size](experiments/website-model-size.md) |
| `--num-ctx`, `--sampling` | Context length and sampling preset, used for the thinking stage | [Model size](experiments/website-model-size.md) |
| `--generation-cap` ✓, `--seconds` ✓, `--tool-budget` ✓, `--answer-retries` ✓ | Budgets, each recorded in the trace | Various |
| `--warm-up` ✓ | Loads the model under test before timing | [Generation cap](experiments/website-generation-cap.md) |
| `--shared-allowlist` ✓ | One approved file list for every task | [Shared allowlist](experiments/website-shared-allowlist.md) |
| `--require-repository-reads` ✓, `--structured-read-recovery` ✓ | Requires a read from each repository and asks for a structured read after an early answer | [Generation cap](experiments/website-generation-cap.md), [Structured read](experiments/website-structured-read.md) |
| `--intent-search` ✓, `--candidate-reads` ✓, `--constrain-candidates` ✓, `--match-first` ✓ | Grouped search windows, read by issued candidate ID, match window first | [Candidate reads](experiments/website-candidate-reads.md), [Match-first](experiments/website-match-first.md) |
| `--enumerate-routes` ✓, `--route-hint` ✓ | Handler-intent searches list HTTP routes, including by class name | [Route enumeration](experiments/website-route-enumeration.md), [Checkpoint](experiments/website-trace-checkpoint.md) |
| `--split-member-queries` ✓ | Dotted queries search the member name | [Article claims](experiments/website-article-claims.md) |
| `--claim-links` ✓, `--chain-check` ✓, `--allow-missing-links` ✓ | Model-claimed links with read, shape, and chain checks, and evidence-backed missing routes | [Link claims](experiments/website-link-claims.md), [Checkpoint](experiments/website-trace-checkpoint.md) |
| `--free-unread-claims` ✓, `--free-rejected-repeats` ✓, `--retry-empty` ✓ | Claims on unread lines and repeats of rejected claims spend no call, and one empty reply is retried | [Model size](experiments/website-model-size.md), [Checkpoint](experiments/website-trace-checkpoint.md) |

## Archived

These still work, so every note reproduces, but they are hidden from `--help`. None is part of the spec 003 result.

| Option | Why archived | Note |
|---|---|---|
| `--evidence-control` | Pilot control with preselected excerpts | [Read-only pilot](experiments/website-read-only.md) |
| `--focus-read-after-search` | Did not elicit reads | [Read focus](experiments/website-read-focus.md) |
| `--rank-search-hits` | Superseded by intent search | [Structured read](experiments/website-structured-read.md) |
| `--check-source-citations`, `--handler-intent-recovery`, `--handler-query` | Grader-assisted feedback, superseded by link claims | [Citation recovery](experiments/website-citation-recovery.md), [Handler intent](experiments/website-handler-intent.md) |
| `--link-checklist` | Grader-assisted upper bound | [Trace coverage](experiments/website-trace-coverage.md) |
| `--recovery-budget`, `--recover-missing-links` | Grader-assisted, no coverage gain | [Reserved recovery](experiments/website-reserved-recovery.md) |
| `--window-lead`, `--window-trail` | Mixed results, not in the final configuration | [Trace coverage](experiments/website-trace-coverage.md), [Article search](experiments/website-article-search.md) |
| `--free-repeat-reads`, `--search-guidance`, `--claim-progress` | Made Books or Article worse | [Article search](experiments/website-article-search.md), [Model size](experiments/website-model-size.md) |
| `--claim-actions` | Made both tasks worse | [Article claims](experiments/website-article-claims.md) |
