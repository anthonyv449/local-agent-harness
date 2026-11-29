# Handler-intent recovery

On a rejected answer with an unread backend route, the harness ran one handler-intent search and offered the model only the new candidates containing a route declaration. The original pinned source, model, match-first policy, and budgets stayed fixed. The first condition let the model choose a literal query. The second reused the task's starting keyword. Neither supplied a filename, line number, or route excerpt.

| Task and query source | Eligible route windows | Required lines read | Final outcome |
|---|---:|---:|---|
| Books, [model query](website-handler-intent-books.jsonl) | 0 | 1/3 | Unverified source citations |
| Books, [task keyword](website-handler-intent-keyword-books.jsonl) | 1 | 2/3 | Unverified source citations |
| Article, [model query](website-handler-intent-article.jsonl) | 0 | 0/3 | Turn limit |
| Article, [task keyword](website-handler-intent-keyword-article.jsonl) | 0 | 0/3 | Tool limit |

Both model-chosen recovery searches returned no matches. With the Books keyword, the model opened BooksFunctions.cs lines 42–50, including the handler and route at lines 43–45. It also opened the frontend fetch but missed the UI call. The earlier match-first run opened the UI and fetch, but missed the backend trigger. Targeted recovery recovered a different missing link without improving total coverage or completing the trace.

The Article keyword yielded no eligible route candidate. Handler intent ranks matching lines and does not guarantee a route result. A follow-up could enumerate actual route declarations first, then rank their route and handler names against the task term. This would make route recovery independent of whether generic keyword windows happen to include a trigger.

Use --handler-intent-recovery with match-first and constrained candidates. Add --handler-query task-keyword for the keyword condition. The feature remains opt-in. All 43 offline tests passed. Neither checkout was modified.
