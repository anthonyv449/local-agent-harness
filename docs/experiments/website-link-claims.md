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

## Next comparisons

- Describe `ui_call` in the tool and the system prompt as the line where the screen or its loader calls the store, rather than the component's definition.
- Return the rejected line's shape problem in plain terms, for example "this line declares a function and makes no call", still without naming an expected line.
- Let a recovery read be followed by one claim turn before the budget is spent.

Reproduce the final pair with `--shared-allowlist --claim-links --tool-budget 12 --answer-retries 4` plus `--generation-cap 1024 --warm-up --require-repository-reads --structured-read-recovery --intent-search --candidate-reads --constrain-candidates --match-first`. All 62 offline tests passed.
