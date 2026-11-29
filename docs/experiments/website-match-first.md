# Open the match window before adjacent code

Compared the match-first rule with the earlier [constrained candidate runs](website-candidate-constraints.md). The model, prompts, source snapshots, search ranking, and budgets were held fixed. Each task ran once per recorded condition.

If an adjacent window is requested before its match window has been fully observed, the harness opens the match window and tells the model what happened. Later adjacent requests proceed normally. Source citations count only the lines actually returned.

| Task | Required citation anchors read before | Required citation anchors read with match-first | Redirects | Final outcome |
|---|---:|---:|---:|---|
| Books | 0/3 | 2/3 | 4 | Unverified source citations |
| Article | 0/3 | 0/3 | 0 | Turn limit |

On Books, redirects opened the UI call at index.js:25 and the frontend fetch at useBookStore.js:13. The model selected a backend candidate around the logic call at lines 55–63, so opening the match first did not reveal the route declaration at line 45. On Article, the model requested the same three ranges as before, with no adjacent requests to redirect. Neither run completed the verified trace.

This isolates the benefit of matching the selected candidate before exploring its neighbors. It cannot repair a poor candidate choice. The [Books](website-match-first-books.jsonl) and [Article](website-match-first-article.jsonl) traces include the actual read ranges and any redirects. Reproduce with the constrained candidate benchmark plus --match-first. The rule remains opt-in. All 42 offline tests passed.
