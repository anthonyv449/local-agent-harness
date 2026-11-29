# Link checklist and wider read lead-in

Two opt-in changes aimed at the frontend links that the [route enumeration](website-route-enumeration.md) runs kept missing. Every run used the same pinned commits, Qwen3-4B on Ollama 0.40.19, 1024-token generation cap, 4096-token context, tool and turn budgets, and the full route-enumeration configuration: required repository reads, structured read recovery, intent search, citation checks, constrained candidates, match-first, and task-keyword handler recovery with route enumeration. Each task ran once per condition.

## Reproducibility check

The unchanged route-enumeration configuration was rerun first. Both tasks reproduced the recorded runs exactly: the same reads, coverage, and outcome. Temperature 0 and model seed 42 make single runs repeatable on this machine, so a difference between conditions here reflects the configuration rather than sampling noise.

| Task | Successful reads | Required links read | Outcome |
|---|---|---:|---|
| [Books](website-route-enumeration-repro-books.jsonl) | useBookStore.js:9–17, BooksFunctions.cs:55–63, BooksFunctions.cs:43–49 | 2/3 (fetch, route) | Unverified source citations, 56.0 s |
| [Article](website-route-enumeration-repro-article.jsonl) | Article.js:117–120, useArticleStore.js:21–29, ArticleFunctions.cs:25–33, ArticleFunctions.cs:39–45 | 1/3 (route) | Tool limit, 26.9 s |

## Changes

- `--link-checklist` adds a user message after any turn whose reads add new lines. It names the required links that have source evidence and the links that do not. The checklist is grader-assisted. Coverage is decided against the expected anchor lines, as the existing citation retry already does. Only link labels reach the model, never unread file IDs or line numbers. The runtime hook is generic (`source_progress`), so a tracker that does not use grader lines can replace it later.
- `--window-lead N` sets how many lines a search window shows before its hit. The default stays 3. The runs below used 6. The trailing context stays 5 lines.

## Results

| Condition | Task | Successful reads | Required links read | Outcome |
|---|---|---|---:|---|
| Baseline (reproduction) | Books | see above | 2/3 | Unverified citations |
| Baseline (reproduction) | Article | see above | 1/3 | Tool limit |
| [Checklist](website-trace-coverage-checklist-books.jsonl) | Books | useBookStore.js:9–17, index.js:16–24, BooksFunctions.cs:55–63 | 1/3 (fetch) | Tool limit, 37.5 s |
| [Checklist](website-trace-coverage-checklist-article.jsonl) | Article | Article.js:117–120, useArticleStore.js:17–25, ArticleFunctions.cs:19–27 | 1/3 (fetch) | Tool limit, 38.4 s |
| [Lead-in 6](website-trace-coverage-lead6-books.jsonl) | Books | useBookStore.js:6–17, useBookStore.js:18–23 | 1/3 (fetch) | Tool limit, 18.2 s |
| [Lead-in 6](website-trace-coverage-lead6-article.jsonl) | Article | Article.js:114–120, useArticleStore.js:18–29, ArticleFunctions.cs:22–33, ArticleFunctions.cs:39–45 | 2/3 (fetch, route) | Turn limit, 55.5 s |
| [Both](website-trace-coverage-both-books.jsonl) | Books | useBookStore.js:6–17, index.js:13–24 | 1/3 (fetch) | Tool limit, 14.9 s |
| [Both](website-trace-coverage-both-article.jsonl) | Article | Article.js:114–120, useArticleStore.js:5–16, Article.js:108–113, Article.js:5–16, useArticleStore.js:35–46 | 0/3 | Generation limit, 71.6 s |

No condition completed a verified trace.

## Observations

- The wider lead-in did what it targeted on Article. The store window grew from 21–29 to 18–29 and covered the fetch on line 20, while route recovery still opened line 41. Article went from 1/3 to 2/3. On Books it changed the model's early searches, five of six came back empty, and the run hit the tool limit before route recovery. Books fell from 2/3 to 1/3.
- The checklist changed behavior. The model opened index.js in both Books checklist runs, which no earlier native run had done. Both index.js windows ended at line 24, one line short of the UI anchor on line 25. The trailing edge of a window can miss a link just as the leading edge did on Article.
- The checklist also removed the route. Handler recovery runs only after the harness rejects an answer. With the checklist the model kept searching and reading instead of answering, so it used most of the eight-call budget first. On Article route recovery never ran. On Books it was requested, but the tool limit came before its read. The checklist and the existing recovery path compete for the same budget. The [tool budget](website-tool-budget.md) rerun confirms this.
- Combining both changes was worse than either alone. The Article run wandered across Article.js and the store, read none of the anchors, and ended at the generation limit.

## Limits

One run per task and condition, two tasks, one model, and a seven- or eight-file allowlist. The checklist uses grader knowledge of anchor coverage, so it measures an upper bound for link tracking rather than a deployable tracker. A lead-in of 6 was chosen after seeing the Article fetch miss by one line, so the Article gain is not an independent confirmation.

## Next comparisons

- Let a checklist miss trigger handler recovery directly, or reserve tool calls for recovery, so the two policies stop competing for the budget.
- Rerun the checklist with a larger tool budget to separate the budget effect from the checklist effect.
- Widen the trailing context together with the lead-in and test on held-out tasks, since Books missed the UI call at the window's trailing edge.

## Reproduce

From the harness directory, set `PYTHONPATH=src` and run `benchmarks/website_read_only.py` with the route-enumeration flags (`--generation-cap 1024 --warm-up --require-repository-reads --structured-read-recovery --intent-search --check-source-citations --candidate-reads --constrain-candidates --match-first --handler-intent-recovery --handler-query task-keyword --enumerate-routes`), then add `--link-checklist`, `--window-lead 6`, or both. In Windows PowerShell 5.1, `>` writes UTF-16 files. Convert traces to UTF-8 before committing so they match the other traces. All 46 offline tests passed. The CLI defaults and both checkouts were unchanged.
