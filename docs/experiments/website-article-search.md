# Article search, claim progress, and window edges

Spec 003, after the [link claims](website-link-claims.md) wording change and tasks T020–T022. Books completes a verified trace with model-claimed links and no grader assistance. Article did not. These runs test three changes aimed at Article, then the window-edge comparison. All runs used the claim configuration from the wording runs: shared allowlist, `--claim-links`, a 12-call budget, 4 answer retries, intent search, constrained candidate reads, match-first, structured read recovery, required repository reads, a 1024-token cap, and the 120 s deadline. None is grader-assisted.

## Changes

- `--free-repeat-reads`: a request for a window already read returns the existing hint without spending a call. The turn limit still caps repeats.
- `--search-guidance`: one general sentence on how to look. It says to search the store's name with usage intent for the UI call, request intent for the fetch, and handler intent for the route. It names no file, line, or task identifier.
- `--claim-progress`: after a read adds lines, the harness reports which of the model's own claims are accepted and which link kinds are unclaimed. It uses no expected lines. It replaces the grader-assisted checklist.
- `--window-trail N`: lines shown after a search hit, default 5. Combined with `--window-lead N` for symmetric windows.

## Results

| Condition | Task | Links read | Claim attempts | Outcome |
|---|---|---:|---:|---|
| Wording only ([earlier](website-link-claims-wording-article.jsonl)) | Article | 0/3 | 0 | Tool limit |
| [Free repeat reads](website-article-search-free-article.jsonl) | Article | 1/3 (UI) | 0 | Tool limit, 70.5 s |
| [Search guidance](website-article-search-guide-article.jsonl) | Article | 1/3 (UI) | 0 | Tool limit, 94.3 s |
| [Both](website-article-search-both-article.jsonl) | Article | 1/3 (UI) | 0 | Tool limit, 61.0 s |
| [Both + claim progress](website-claim-progress-article.jsonl) | Article | 1/3 (UI) | 0 | Tool limit, 62.4 s |
| [Both + claim progress](website-claim-progress-books.jsonl) | Books | 2/3 (UI, route) | 3 | Unverified citations, 39.2 s |
| [Window 6/6](website-window-edges-article.jsonl) | Article | 1/3 (UI) | 0 | Tool limit, 22.2 s |
| [Window 6/6](website-window-edges-books.jsonl) | Books | 3/3 | 4 | Answer, 7/8 checks, 67.8 s |

## Findings

- **Article reads the loader now but never claims.** Every change moved Article from 0/3 to 1/3. In each run it opened an `Article.js` window covering the loader call on line 19. It still made zero `claim_link` calls in all five runs, including with claim progress messages after each read. It never opened the store's fetch on line 20 or the route on line 41. Article's problem is no longer finding the loader. It is not using the claim tool, and not following the store into its request.
- **Extra guidance hurt Books.** With search guidance, free repeats, and claim progress all on, Books read only two links. A fetch claim was rejected, and it then answered four times without reading the fetch line. The wording-only configuration remains the Books configuration that passes.
- **The symmetric window traded one Books link for another.** With a 6/6 window, Books read all three links and claimed all three. Its accepted UI claim was `index.js:18`, `const bookStore = useBookStore.getState();`. That line calls the store, so the shape check accepted it, but it is not one of the expected anchors (20, 25, 29), so 7 of 8 checks passed. The expected anchors were not changed after this result. Whether line 18 should count is left for review, because changing the grader after seeing an answer is how the Books anchor gap was found, and it should be decided before more runs rather than after.
- On Article the wider window reached the same UI read with far fewer calls (22.2 s), then spent its remaining calls on four empty searches.

## Decision and prompt alignment

- **T033.** A loader line whose only store use is `getState()`, such as Books `index.js:18`, does not count as the UI call. Decided 2026-11-29 by the project owner. The grader anchors are unchanged. The claim check now rejects such lines with "That line only reads the store's state. Claim the line that calls a store action or the store hook." All expected lines in all five tasks still pass the check.
- **T032.** The Article task now uses the same wording as Books: trace the screen "to the Azure Functions handler that supplies its article" and "cite the committed UI, store, and API lines." The old wording is kept in a comment in `benchmarks/website_tasks.py`. Article runs before this date used the old prompt.

| Run | Task | Links read | Claim attempts | Outcome |
|---|---|---:|---:|---|
| [Aligned prompt](website-aligned-prompt-books.jsonl) | Books | 3/3 | 4 | Answer, 8/8 checks, 51.5 s |
| [Aligned prompt](website-aligned-prompt-article.jsonl) | Article | 1/3 (UI) | 0 | Deadline (`model_timeout`), 120.0 s |

Books, whose prompt did not change, passed again with the same claims. Article still made no claim attempts. It answered early three times, received the claim feedback each time, and responded with more searches, five of them for nearly identical results. This is the first website run to end at the 120 s deadline. Under the agreed rule it is recorded as a deadline outcome, not an agent failure, and the deadline stays at 120 s.

Prompt wording does not explain why Article never claims. The traces record metadata only, so they cannot show what the model wrote instead. The next step needs the model's early answer text for one Article run, inspected locally and not committed, as the constitution requires.

## Status against spec 003

- Books passes with no grader assistance and repeats exactly, using the wording-only configuration.
- Article does not pass in any configuration without grader assistance. SC-001 is not met, so the held-out checkpoint (T023) has not run.

## Next comparisons

- Inspect one Article run's early answers locally to see why it never calls `claim_link`.
- Give the store-to-request step its own guidance, since Article never followed `loadArticle` into the store.

All 65 offline tests passed. CLI defaults are unchanged.
