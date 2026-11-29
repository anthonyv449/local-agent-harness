# Reserved recovery calls

Spec 003, tasks T012–T015. The [tool budget](website-tool-budget.md) rerun showed that route recovery succeeds when it has calls left. This comparison tries to keep that gain within roughly the original budget by reserving calls for recovery instead of adding calls overall.

## Change

- `--recovery-budget N` reserves N of the tool budget for harness-started recovery: structured read recovery, structured citation actions, handler-intent recovery, and the new missing-link recovery. The model's own calls cannot spend the reserve. Recovery spends the reserve first, then exploration calls.
- `--recover-missing-links` acts when the model's own calls run out. Instead of ending the run, the harness drops the over-budget call and searches for each link that still lacks a read: usage intent for the UI call, request intent for the fetch, and handler intent with route enumeration for the route. The model then picks one of the new candidates to open. When nothing is left to try, or the budget is spent, the harness asks for a tool-free answer.
- Missing links are decided from expected lines, like the existing citation checks, so this mode is grader-assisted.
- `--seconds` now sets the run deadline. It stayed at 120 s for these runs.

## Runs

Same pinned commits, model, settings, shared allowlist, and route-enumeration flags as the [shared allowlist baseline](website-shared-allowlist.md). The condition used `--tool-budget 9 --recovery-budget 3 --recover-missing-links`, so six calls for the model and three in reserve.

| Task | Condition | Successful reads | Required links read | Outcome |
|---|---|---|---:|---|
| Books | Baseline, 8 calls | useBookStore.js:9–17, BooksFunctions.cs:55–63, BooksFunctions.cs:43–49 | 2/3 (fetch, route) | Unverified source citations, 42.2 s |
| [Books](website-reserved-recovery-books.jsonl) | 6 + 3 reserved | Same three reads | 2/3 (fetch, route) | Unverified source citations, 56.2 s |
| Article | Baseline, 8 calls | Article.js:117–120, ArticleFunctions.cs:6–14, ArticleViewPublisher.cs:31–36, ArticleFunctions.cs:39–45 | 1/3 (route) | Tool limit, 46.6 s |
| [Article](website-reserved-recovery-article.jsonl) | 6 + 3 reserved | Same four reads | 1/3 (route) | Turn limit, 62.2 s |

Coverage did not change on either task.

## What happened

- **Books never reached missing-link recovery.** Its two citation retries ended the run first, with only five of six exploration calls used. The reserve went to structured read recovery and handler recovery, which found the route as before.
- **Article used up the reserve before missing-link recovery could finish.** Handler recovery spent two reserved calls finding the route. When the model's calls ran out, missing-link recovery started for the UI call and found eight new candidates. The candidate read would have been the fourth reserved call, so the budget was spent and the harness asked for the answer.
- The mechanism worked as designed in both runs. Recovery ran after exploration was exhausted and never exceeded its reserve. The reserve was too small once the older recovery paths shared it, and the citation-retry limit can end a run before exploration is exhausted.

## Next comparisons

- Give missing-link recovery its own reserve, separate from handler and structured recovery, or a reserve of 4–5 calls.
- Start missing-link recovery on the first citation retry instead of waiting for exhaustion, so Books reaches it.
- Model-tracked links (T016–T019) replace the grader-assisted trigger in both cases.

Reproduce with the route-enumeration flags plus `--shared-allowlist --tool-budget 9 --recovery-budget 3 --recover-missing-links`. All 57 offline tests passed.
