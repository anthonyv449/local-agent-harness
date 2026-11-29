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

## Stage 2: thinking on

Same model and the stage 1 configuration, with thinking on. Four settings changed with it and are recorded as part of the condition: a 300 s deadline, a 2048-token generation cap because reasoning counts against it, an 8192-token context, and Qwen's published thinking-mode sampling (temperature 0.6, top-p 0.95, top-k 20) with the seed still fixed. The model stayed fully on the GPU at 6.2 GiB. Only the length of the reasoning was recorded.

| Run | Task | Links read | Checks | Outcome | Turns | Generated tokens | Reasoning chars |
|---|---|---:|---:|---|---:|---:|---:|
| [8B, no thinking](website-8b-nothink-books.jsonl) | Books | 3/3 | 8/8 under the T038 anchor | Answer, 26.9 s | 9 | 358 | — |
| [8B, thinking](website-8b-think-books.jsonl) | Books | 3/3 | 8/8 | Answer, 133.7 s | 9 | 4,121 | 14,709 |
| [8B, no thinking](website-8b-nothink-article.jsonl) | Article | 2/3 (UI, fetch) | — | Tool limit, 51.6 s | 13 | 390 | — |
| [8B, thinking](website-8b-think-article.jsonl) | Article | 1/3 (UI) | — | Turn limit, 287.0 s | 16 | 9,002 | 34,088 |

**Thinking did not help on this benchmark.**

- Books passed, but took five times as long and generated eleven times as many tokens. It also tried to claim all three links before reading any of them, which wasted three calls that the no-thinking run did not spend.
- Article did worse than without thinking. It claimed the UI call, then made six rejected fetch and route guesses, several on lines it had not read, and ended at the turn limit after 287 s, close to the new 300 s deadline.
- Each thinking turn produced about 2,000 characters of reasoning and took around 20 s. That cost is per turn, so it grows with every step an agent takes.

Thinking also changed sampling, context, cap, and deadline at once, so this stage cannot say which part caused the regression. It does show that turning thinking on is not a quick fix for Article's guessed claims.

## Free unread claims and a larger budget (T041)

`--free-unread-claims` rejects a claim on an unread line as before, with "Read that line before claiming it", but spends no call. The turn limit still bounds repeated guesses. Runs used the stage 1 configuration: Qwen3 8B, thinking off, 120 s, 1024-token cap, 4096 context, greedy sampling.

| Run | Task | Links read | Claims accepted | Checks | Outcome |
|---|---|---:|---|---:|---|
| [Free unread claims](website-8b-unread-books.jsonl) | Books | 3/3 | all three | 8/8 | Answer, 26.9 s |
| [Free unread claims](website-8b-unread-article.jsonl) | Article | 2/3 (UI, fetch) | ui_call, fetch | — | Tool limit, 51.6 s |
| [+ 16-call budget](website-8b-budget16-books.jsonl) | Books | 3/3 | all three | 8/8 | Answer, 16.5 s |
| [+ 16-call budget](website-8b-budget16-article.jsonl) | Article | 2/3 (UI, fetch) | ui_call, fetch | — | Empty response, 48.6 s |

- **Free unread claims did not change Article.** Its trace matched stage 1 exactly. Its wasted calls were two shape-rejected guesses on lines it had read, plus two re-claims of the UI line, so no unread-line rejection occurred. Books passed again, now with its unread route claim free.
- **A 16-call budget got Article past the fetch.** With four more calls it searched for the route, got one empty result, and opened `ArticleFunctions.cs` 19–27. The route trigger is on line 41. The model then returned an empty reply with no text and no tool call, which the harness treats as a fatal `empty_response`.

Article now fails at the route step instead of the fetch step. Two things block it: route search lands on the wrong part of the file, and an empty reply ends the run rather than prompting a retry.

## Empty-reply retry and route enumeration (T042)

- `--retry-empty` answers one empty reply with "Your last reply was empty. Continue with a tool call, or answer if every requirement is met." A second empty reply still ends the run.
- `--enumerate-routes` is now allowed in claim mode. A search with handler intent lists HTTP trigger routes instead of literal matches.

Same configuration as the 16-call budget runs, plus both flags.

| Run | Task | Links read | Claims accepted | Checks | Outcome |
|---|---|---:|---|---:|---|
| [Routes + empty retry](website-8b-routes-books.jsonl) | Books | 3/3 | all three | 8/8 | Answer, 27.0 s |
| [Routes + empty retry](website-8b-routes-article.jsonl) | Article | 2/3 (UI, fetch) | ui_call, fetch | — | Deadline (`model_timeout`), 120.0 s |

- The empty-reply retry did its job. Article continued past the point where the 16-call run ended.
- Route enumeration never ran. It applies only to searches with handler intent, and the model never asked for that intent. Its route searches were literal, and it again opened `ArticleFunctions.cs` 19–27 instead of the trigger on line 41.
- The run ended at the 120 s deadline during a further search. Under the agreed rule this is a deadline outcome, not an agent failure. Article now takes long enough on this hardware that 120 s, not the tool budget, decides where it stops.

## 300 s deadline

The T042 Article run was repeated with `--seconds 300` and nothing else changed.

| Run | Task | Claims accepted | Outcome |
|---|---|---|---|
| [120 s](website-8b-routes-article.jsonl) | Article | ui_call, fetch | Deadline, 120.0 s |
| [300 s](website-8b-300s-article.jsonl) | Article | ui_call, fetch | Tool limit, 30.6 s |

The two runs made identical decisions: the same searches, reads, and claims, in the same order. They differ only in timing. In the 120 s run, four model calls (steps 8, 11, 15, and 17) took 10–22 s each. In the 300 s run the same calls, with the same prompt and output token counts, took about 1 s each. Something else was most likely using the GPU during the first run.

So the 120 s deadline did not limit Article's agent behavior. The earlier note's reading that time decided where Article stops was wrong for this configuration. The tool budget is the real limit: Article spends its 16 calls without reaching the route trigger on line 41, because its route searches are literal and never use handler intent.

This also shows that wall-clock time on this machine can vary about twentyfold for identical work. Deadline outcomes should stay separate from agent outcomes, and time is a poor basis for comparing strategies here.

## Next comparisons

- Steer route searches to handler intent, since enumeration only helps when the model asks for it.
- Keep thinking off for spec 003 runs. Revisit it later as a planning experiment, for example on recovery turns only.

All 69 offline tests passed.
