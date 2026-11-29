# Tool budget with the link checklist

Spec 003, task T011. The [trace coverage](website-trace-coverage.md) runs lost the backend route when the grader-assisted checklist was on. This rerun asks whether that came from running out of tool calls or from the checklist itself. It repeats the checklist condition exactly, on the pilot allowlist, and changes only the tool budget from 8 to 12. The turn limit follows the budget, from 10 to 14.

| Task | Budget | Tool calls used | Successful reads | Required links read | Outcome |
|---|---:|---:|---|---:|---|
| [Books](website-trace-coverage-checklist-books.jsonl) | 8 | 8 | useBookStore.js:9–17, index.js:16–24, BooksFunctions.cs:55–63 | 1/3 (fetch) | Tool limit, 37.5 s |
| [Books](website-tool-budget-checklist12-books.jsonl) | 12 | 11 | Same, plus BooksFunctions.cs:43–49 | 2/3 (fetch, route) | Unverified source citations, 61.1 s |
| [Article](website-trace-coverage-checklist-article.jsonl) | 8 | 8 | Article.js:117–120, useArticleStore.js:17–25, ArticleFunctions.cs:19–27 | 1/3 (fetch) | Tool limit, 38.4 s |
| [Article](website-tool-budget-checklist12-article.jsonl) | 12 | 12 | Same, plus ArticleFunctions.cs:39–45 | 2/3 (fetch, route) | Turn limit, 99.8 s |

With four more calls, route recovery ran on both tasks and opened the correct trigger: `BooksFunctions.cs:45` and `ArticleFunctions.cs:41`. The checklist's earlier losses were a budget effect, not confusion. Both tasks reached 2/3, which ties the best pilot results, and Books opened all three relevant files for the first time.

## Correction

The trace coverage note said route recovery never ran with the checklist on. That holds for Article. On Books it was requested, but the run hit the tool limit before the recovery read.

## What is still missing

Both remaining misses are the UI call into the store.

- Books opened `index.js` lines 16–24. The anchor is line 25, one line past the window's end.
- Article only ever opened `Article.js` lines 117–120. Its anchor is the loader call on line 19, which no read reached.

The trailing-edge and window tasks (T020–T022) and model-tracked links (T016–T019) target these. Reserved recovery (T012–T015) should keep the route gain without the slower 12-call runs. The 12-call Article run took 99.8 s against a 120 s deadline.

## Limits

One run per task and condition on the pilot allowlist, to match the earlier checklist runs. The checklist is grader-assisted and cannot count toward SC-001.

Reproduce with the route-enumeration flags plus `--link-checklist --tool-budget 12`. All 54 offline tests passed.
