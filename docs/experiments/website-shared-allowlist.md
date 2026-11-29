# Shared allowlist baseline

Spec 003, task T006. Both tasks ran with the full route-enumeration configuration from the [trace coverage](website-trace-coverage.md) note on the same pinned commits, model, settings, and budgets. The only change was `--shared-allowlist`. Every task now sees the same 10 frontend files and 7 API files, including the Home, Resume, and Writings screens, the Users and Auth functions, and the article-view publisher. The pilot gave each task about seven files.

Before the comparison, the refactored benchmark reran Books with the pilot list. It matched the recorded [reproduction](website-route-enumeration-repro-books.jsonl) read for read, so moving the task definitions into `benchmarks/website_tasks.py` did not change behavior.

| Task | Allowlist | Successful reads | Required links read | Outcome |
|---|---|---|---:|---|
| Books | Pilot | useBookStore.js:9–17, BooksFunctions.cs:55–63, BooksFunctions.cs:43–49 | 2/3 (fetch, route) | Unverified source citations, 56.0 s |
| [Books](website-shared-allowlist-books.jsonl) | Shared | Same three reads | 2/3 (fetch, route) | Unverified source citations, 42.2 s |
| Article | Pilot | Article.js:117–120, useArticleStore.js:21–29, ArticleFunctions.cs:25–33, ArticleFunctions.cs:39–45 | 1/3 (route) | Tool limit, 26.9 s |
| [Article](website-shared-allowlist-article.jsonl) | Shared | Article.js:117–120, ArticleFunctions.cs:6–14, ArticleViewPublisher.cs:31–36, ArticleFunctions.cs:39–45 | 1/3 (route) | Tool limit, 46.6 s |

Books was unaffected. Its searches ranked the same files first, and the extra files never surfaced.

Article kept the same coverage but took a different path. It skipped the store entirely and opened the article-view publisher, which the wider list now includes. That file matches "Article" and sits close to the real handler, so it acted as the distractor it was added to be. Route recovery still found `GET articles/{slug?}` on line 41.

These are the baselines for the rest of spec 003. Later comparisons use the shared allowlist unless noted. Each task ran once, which the reproduction check supports for this configuration.

Reproduce with the route-enumeration flags plus `--shared-allowlist --trace-out <file>`. All 53 offline tests passed.
