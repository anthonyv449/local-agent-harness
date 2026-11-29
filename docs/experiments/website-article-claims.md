# Why Article does not claim, and member-name search

Spec 003, tasks T034–T035. Every Article run with link claims ended with zero `claim_link` calls. Traces store metadata only, so one Article run was repeated with the model's replies logged to a temporary file outside the repository. That file was read and not committed. The settings matched the [aligned prompt](website-aligned-prompt-article.jsonl) run.

## What the replies showed

- **Dotted searches never reach the store.** After its first early answer, the model searched for `articleStore.loadArticle` six times, changing only the intent. That literal string appears only at the call site, `Article.js:19`. The store defines the method as `loadArticle:`, so these searches could never lead to the fetch.
- **The model knew the UI line but answered instead of claiming.** All four of its answers cited `Article.js` line 19 as the UI call. After each claim reminder it searched again instead of claiming.
- **It made up the backend half.** Its answers gave the method as "GET (inferred from typical article retrieval patterns)", inferred the route template from frontend path handling, and named the class `ArticleFunctions` as the handler. It had not read the route at that point. The claim requirement caught this, because the harness rejects answers without accepted claims. A plain answer check would not have.

## Change

`--split-member-queries`: a dotted query such as `store.loadThing` searches the member name `loadThing` instead, and the result says so. Undotted queries are unchanged. This is not grader-assisted.

## Runs

Claim configuration as in the [aligned prompt](website-article-search.md#decision-and-prompt-alignment) runs, plus the flags shown. None is grader-assisted.

| Condition | Task | Links read | Claims | Outcome |
|---|---|---:|---|---|
| [Member queries](website-member-query-article.jsonl) | Article | 3/3 | none | Tool limit, 79.5 s |
| [Member queries](website-member-query-books.jsonl) | Books | 3/3 | all three accepted | Answer, 8/8 checks, 25.6 s |
| [Member queries + claim progress](website-member-query-progress-article.jsonl) | Article | 1/3 (UI) | ui_call `Article.js:19` accepted; fetch `Article.js:19` and route `ArticleFunctions.cs:39` rejected | Turn limit, 40.4 s |
| [Member queries + claim progress + free repeats](website-member-query-progress-free-article.jsonl) | Article | 1/3 (UI) | Same as above | Turn limit, 44.6 s |

## Findings

- **Article read every link without grader help for the first time.** With member-name search, its search for the store method opened `useArticleStore.js` 14–22, which covers the fetch on line 20. It later opened `ArticleFunctions.cs` 38–46, which covers the route on line 41. It still made no claims and ran out of tool calls.
- **Claim progress produced Article's first claims, but it stopped reading.** With progress messages, the model claimed the UI call correctly at `Article.js:19`, the first accepted Article claim. It then guessed the fetch at the same line and the route at line 39, the `[Function("GetArticles")]` attribute two lines above the trigger. Both were rejected with plain hints. It answered three more times without reading further, and the run ended at the turn limit. Free repeat reads made no difference.
- **Books is unaffected.** It passed all checks with member-name search on.

The two Article halves now work separately. Member-name search gets the reads, and claim progress gets claims. Together, the progress messages pull the model toward claiming before it has followed the store. A combined run reached only the UI link.

## Forced actions after early answers (T036)

`--claim-actions` turns on the existing structured action step in claim mode. After an early answer the model must choose a structured search or read instead of answering again. Handler recovery stays off, so the step uses no grader lines. Claim progress now also waits until both repositories have been opened. All runs below add member-name search.

| Condition | Task | Links read | Claims | Outcome |
|---|---|---:|---|---|
| [Actions](website-claim-actions-article.jsonl) | Article | 1/3 (UI) | none | Tool limit, 39.6 s |
| [Actions + progress](website-claim-actions-progress-article.jsonl) | Article | 1/3 (UI) | none | Tool limit, 45.2 s |
| [Actions + progress](website-claim-actions-progress-books.jsonl) | Books | 3/3 | ui_call, fetch accepted; route rejected | Turn limit, 50.7 s |
| [Actions with claim as a choice](website-claim-actions-v2-article.jsonl) | Article | 1/3 (UI) | ui_call accepted; fetch and route rejected | Tool limit, 43.7 s |
| [Actions with claim as a choice](website-claim-actions-v2-books.jsonl) | Books | 2/3 (UI, fetch) | ui_call, fetch accepted; route rejected four times | Turn limit, 44.7 s |

Forced actions made both tasks worse.

- In the first version the step offered only search and read. Article's forced searches returned no matches five times in a row. Books read the route but was then forced into empty searches instead of claiming it.
- In the second version the step could also claim. Books then claimed the wrong route line four times in a row instead of searching, and Article guessed the fetch and route lines as before.

Without forced actions, Books passes and Article reads all three links. `--claim-actions` stays off and is kept only to reproduce these runs.

## Next comparisons

- Combine member-name search with a claim prompt that appears only once all three link kinds have been read in some window, rather than after every read.
- Try a larger model or a longer context, since each change that helps one step costs another on this 4B model.
- Track invented facts. The logged answers show the model filling unread links from "typical patterns".

All 67 offline tests passed. CLI defaults are unchanged.
