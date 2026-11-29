# Model-tracked link claims

Spec 003, tasks T016–T019. These are the first runs with no grader-assisted option: no citation checks, no link checklist, and no handler recovery triggered from expected lines. They are the only kind that can count toward SC-001.

## Change

- `claim_link {link, file_id, line}` lets the model claim `ui_call`, `fetch`, or `route`. The harness accepts a claim only if the line was read in this run and has the link's shape: a call outside a store file for `ui_call`, a `fetch` or `withApiPath` request in the website for `fetch`, and an `HttpTrigger` route in the API for `route`. A rejection names only the claim's own problem: `unread_line`, `shape_mismatch`, or `unknown_file`.
- When all three claims are accepted, the next turn offers no tools. It repeats the model's own claims and asks for the three links in a fixed format, then the requested names.
- An early answer gets feedback naming the link kinds without accepted claims. That is the model's own state, not grader knowledge. `--answer-retries` sets how many such retries are allowed. The default stays 2.
- Every expected line in all five tasks passes the shape check. The check was verified against the pinned commits before the final runs.

Common settings: pinned commits, Qwen3-4B, shared allowlist, 1024-token cap, 120 s deadline, intent search, constrained candidate reads, match-first, structured read recovery, required repository reads, and a 12-call budget, since claims spend calls.

## Runs

| Condition | Task | Links read | Accepted claims | Outcome |
|---|---|---:|---|---|
| [Claims](website-link-claims-books.jsonl) | Books | 3/3 | route, ui_call | Unverified citations, 32.0 s |
| [Claims](website-link-claims-article.jsonl) | Article | 0/3 | none | Turn limit, 36.9 s |
| [Claims + reserved missing-link recovery](website-link-claims-recovery-books.jsonl) | Books | 3/3 | route | Unverified citations, 46.7 s |
| [Claims + reserved missing-link recovery](website-link-claims-recovery-article.jsonl) | Article | 1/3 | none | Turn limit, 71.3 s |
| [Claims, 4 retries](website-link-claims-retries4-books.jsonl) | Books | 3/3 | all three | Answer, failed citation checks, 38.3 s |
| [Claims, 4 retries](website-link-claims-retries4-article.jsonl) | Article | 2/3 | none | Unverified citations, 46.1 s |
| [Claims, 4 retries, claims repeated](website-link-claims-final-books.jsonl) | Books | 3/3 | all three | Answer, 1 of 3 citations, 37.7 s |
| [Claims, 4 retries, claims repeated](website-link-claims-final-article.jsonl) | Article | 2/3 | none | Unverified citations, 46.2 s |
| [Final: tightened shape check](website-link-claims-v2-books.jsonl) | Books | 3/3 | route, fetch | Turn limit, 37.2 s |
| [Final: tightened shape check](website-link-claims-v2-article.jsonl) | Article | 2/3 | none | Unverified citations, 46.2 s |

No run produced a verified trace. The final pair is the current result for this configuration.

## Findings

- **Books reads every link without grader help.** It read all three links in every Books run. That had never happened in a configuration without grader feedback.
- **The model claims definitions as the UI call.** Its UI claims were `index.js:24` (`function Books() {`) and `index.js:17` (`export const loader = async () => {`). Both declare code rather than calling the store. The valid calls on lines 20, 25, and 29 were already read.
- **An early shape check was too loose.** It accepted line 17 because it read `async (` as a call. The two "Answer" rows above passed on that bad claim and do not count. The check now excludes keywords and declarations. Offline tests and a check of every expected line cover the change.
- **Answers ignored the repeated claims.** Even with its own accepted claims restated, the model listed where things were defined. The fixed three-line format was added for the final runs, which did not reach the answer turn.
- **Article never claims.** It reads two links in its later runs but never calls `claim_link`. It keeps answering early or searching until a limit.
- **Missing-link recovery competed with claims.** Recovery reads used the reserve, and the budget was spent before the model could claim what recovery found.

## Clearer ui_call wording and plain rejections

The tool description and system prompt now define `ui_call` as the line in the screen file where the component or its route loader calls the store, not the line that declares the component or loader. They also ask the model to claim each link as soon as it has read it. A shape rejection now explains the claimed line's own problem in plain words, for example "That line has no HttpTrigger attribute with a Route." Hints never name a line number or where the right line is, and a test checks that. Everything else matched the final pair above.

| Run | Task | Links read | Claims | Checks | Outcome |
|---|---|---:|---|---:|---|
| [Wording](website-link-claims-wording-books.jsonl) | Books | 3/3 | ui_call `index.js:20`, fetch `useBookStore.js:13`, route `BooksFunctions.cs:58` rejected, then `BooksFunctions.cs:45` | 8/8 | Answer, 51.2 s |
| [Wording, repeat](website-link-claims-wording-books-repeat.jsonl) | Books | 3/3 | Identical claims in the same order | 8/8 | Answer, 26.3 s |
| [Wording](website-link-claims-wording-article.jsonl) | Article | 0/3 | none | — | Tool limit, 65.4 s |

**Books completed a verified trace with no grader-assisted option.** The pilot event records `grader_assisted: false`. The answer listed `ui_call: website/remotes/books/index.js:20`, `fetch: website/remotes/books/store/useBookStore.js:13`, and `route: api/BooksFunctions.cs:45` in the requested format, then named `Books`, `useBookStore`, `/books`, `GET`, `books`, and `SearchBooks`. The repeat matched read for read and claim for claim, so the Books part of SC-004 holds. Elapsed time differed, but the deadline was not reached in either run.

The plain rejection did real work. The model first claimed `BooksFunctions.cs:58`, a logic line. The reply said the line had no `HttpTrigger` with a `Route`, and the model searched again on its own, opened lines 42–50, and claimed line 45.

**Article regressed to 0/3 and made no claims.** It opened `Article.js:117–120`, the distractor publisher, and two `ArticleFunctions.cs` windows, then requested windows it had already read twice and ran out of calls. It never opened the store or the loader near `Article.js:19`. Its first search for "Article" ranks the end of `Article.js` and API files ahead of the loader. The wording cannot help with a file region the model never opens.

SC-001 needs Article and a held-out task as well, so it is not yet met. Books is a tuning task, and the held-out checkpoint has not run.

## Next comparisons

- Article: the first search never surfaces the loader or the store. Compare a search hint toward the screen's loader, or stop repeated already-read requests from spending calls.
- Let a recovery read be followed by one claim turn before the budget is spent.

Reproduce the final pair with `--shared-allowlist --claim-links --tool-budget 12 --answer-retries 4` plus `--generation-cap 1024 --warm-up --require-repository-reads --structured-read-recovery --intent-search --candidate-reads --constrain-candidates --match-first`. All 62 offline tests passed.
