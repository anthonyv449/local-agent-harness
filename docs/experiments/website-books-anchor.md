# Books UI anchor correction

## The gap

The Books grader accepted only `index.js` lines 25 and 29 for the UI call into the store. Line 25 is the component's `useBookStore()` hook and line 29 is the `loadBooks()` call in its effect. It did not accept line 20, where the route loader calls `await bookStore.loadBooks()`.

That was inconsistent with every other task. The Article anchor is its loader call (`Article.js:19`), and all three held-out tasks use loader calls (`Article.js:24`, `writings/index.js:22`, `resume/index.js:8`). Spec 003 found the gap while writing shape checks for model-claimed links. Books now accepts lines 20, 25, and 29. The other tasks are unchanged.

## Earlier runs, re-scored

Re-scored from the recorded read ranges. Coverage counts links whose anchor lines were read.

| Run | index.js lines read | UI link before | UI link now |
|---|---|---|---|
| [Candidate reads, candidate IDs](website-candidate-reads-books-candidates.jsonl) | 16–24 | Missed | Read |
| [Trace coverage, checklist](website-trace-coverage-checklist-books.jsonl) | 16–24 | Missed | Read |
| [Trace coverage, both](website-trace-coverage-both-books.jsonl) | 13–24 | Missed | Read |
| [Tool budget, checklist with 12 calls](website-tool-budget-checklist12-books.jsonl) | 16–24 | Missed | Read |

The 12-call checklist run had read all three links. The grader-assisted feedback then told the model the UI link was still missing, which pushed it away from a complete answer. The earlier notes describe Books as missing line 25 by one line. With the corrected anchor those runs had the UI evidence. Their tables are left as recorded and this note is the correction.

## Rerun

The 12-call checklist condition was rerun on Books with the corrected grader, on the pilot allowlist, otherwise unchanged.

| Run | Successful reads | Checks passed | Outcome |
|---|---|---:|---|
| [Books, checklist, 12 calls](website-books-anchor-checklist12.jsonl) | useBookStore.js:9–17, index.js:16–24, BooksFunctions.cs:55–63, BooksFunctions.cs:43–49 | 8/8 | Answer, 62.4 s |

The answer cited `index.js:20`, `useBookStore.js:13`, and `BooksFunctions.cs:45` and named `Books`, `useBookStore`, `/books`, `GET`, and `SearchBooks`. This is the first fully verified trace in the project.

It does not meet SC-001. The checklist and citation checks both use grader knowledge, and Books is a tuning task. It does show that the harness, model, and budget can complete a trace once feedback is accurate.

Article was not rerun because its anchors did not change. All 57 offline tests passed.
