# Model size: Qwen3 8B without thinking

Spec 003, stage 1 of the model comparison. Every earlier run used `qwen3:4b-instruct-2507-q4_K_M`. This stage changes only the model, to `qwen3:8b` (Q4_K_M, 8.2B parameters, digest `500a1f067a9f…`), with thinking turned off. Qwen3 8B is a hybrid model that thinks by default, so the harness now sends `think: false` explicitly. Everything else matched the [member-name search](website-article-claims.md) configuration: shared allowlist, link claims, 12-call budget, 4 answer retries, member-name search, 1024-token cap, 4096-token context, temperature 0, seed 42, and the 120 s deadline. No grader-assisted option was on.

Ollama placed the model fully on the GPU at 5.6 GiB.

## Harness changes

- `--model` selects an approved model. Each approved model has a pinned digest, and the run fails if the local digest differs.
- `--think on|off` is required for hybrid models and refused for models without thinking.
- Warm-up now loads the model under test. It previously always loaded the default 4B model.
- When thinking is on, only the length of the reasoning text is recorded, as `thinking_chars`. The text itself is never kept, per the constitution.

## Runs

| Model | Task | Links read | Claims | Checks | Outcome |
|---|---|---:|---|---:|---|
| 4B ([earlier](website-member-query-books.jsonl)) | Books | 3/3 | all three | 8/8 | Answer, 25.6 s |
| [8B, no thinking](website-8b-nothink-books.jsonl) | Books | 3/3 | fetch `useBookStore.js:12`, ui_call `index.js:25`, route `BooksFunctions.cs:45` | 7/8 | Answer, 26.9 s |
| 4B ([earlier](website-member-query-article.jsonl)) | Article | 3/3 | none | — | Tool limit, 79.5 s |
| [8B, no thinking](website-8b-nothink-article.jsonl) | Article | 2/3 (UI, fetch) | ui_call `Article.js:19` (accepted three times), fetch `useArticleStore.js:20` | — | Tool limit, 51.6 s |

## Findings

- **The 8B model works the way the claim design intended.** It claimed links as it read them and never answered early, in either task. The 4B model answered early four or more times per run.
- **Books used far fewer calls.** It searched once, read three windows, made four claims, and answered. Its only miss is the fetch citation. It claimed `useBookStore.js:12`, `const url = withApiPath("/books");`, and the Books grader accepts only line 13, the `fetch(url)` call. The Writings list task accepts both its URL line and its fetch line (10 and 11). Whether Books should accept line 12 is an open decision for the project owner. The grader was not changed.
- **Article made its first accepted fetch claim.** It claimed the UI call at `Article.js:19` and the fetch at `useArticleStore.js:20`, reaching the store through member-name search. It ran out of calls before the route, partly because it re-claimed the already accepted UI line twice, and also made two guessed claims that were rejected.

## Fetch anchor decision and free repeat claims

- **T038.** The project owner decided on 2026-11-29 that the fetch link is the store line that builds the request URL or sends it, for every task. Books now accepts `useBookStore.js` lines 12 and 13. Article, Article viewed, and Writings list already followed this rule. Under it, the first 8B Books run above would have passed 8/8.
- **T040.** With `--free-repeat-reads`, re-claiming an already accepted link returns "already accepted" and spends no call.

| Run | Task | Links read | Claims | Checks | Outcome |
|---|---|---:|---|---:|---|
| [8B, free repeats](website-8b-free-books.jsonl) | Books | 3/3 | fetch `:12`, ui_call `:25`, route `:45` | 8/8 | Answer, 18.0 s |
| [8B, free repeats, repeat](website-8b-free-books-repeat.jsonl) | Books | 3/3 | Identical | 8/8 | Answer, 16.6 s |
| [8B, free repeats](website-8b-free-article.jsonl) | Article | 1/3 (UI) | ui_call accepted; five rejected fetch or route guesses | — | Tool limit, 44.5 s |
| [8B, free repeats, repeat](website-8b-free-article-repeat.jsonl) | Article | 1/3 (UI) | Identical | — | Tool limit, 22.9 s |

**Books passes on the 8B model and repeats exactly**, with no grader assistance, in under 20 s.

**Article got worse with free repeat claims.** In stage 1 the re-claim of the UI line was answered "accepted", and the model moved on to the store. Now the answer is "already accepted", and the model responds by guessing fetch and route claims on lines it has not read. Five guesses were rejected, each spending a call, and it ran out before reaching the fetch. The repeat run matched exactly, so this is a real effect of the change, not noise.

## Next comparisons

- Reject claims on unread lines without spending a call, or cap guessed claims, since Article now spends its budget on them.
- Stage 2: the same model with thinking on, with a longer deadline and generation cap recorded as part of that condition.

All 69 offline tests passed.
