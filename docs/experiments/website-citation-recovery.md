# Intent-aware repository search and citation recovery

The website pilot compared the older declaration/route ranking with the new optional intent-aware search. Exact identifier boundaries outrank substrings, then the requested intent ranks definitions, uses, requests, or handlers. Grouped search windows include nearby code and reserve a slot per matching repository. Search results are leads. The harness records the actual numbered lines returned by read_source.

The benchmark requires evidence for the UI-to-store call, frontend HTTP request, and backend route. It checks each citation against the expected link and against the lines actually read. If a relevant line is unread, the model chooses a structured read or refined search. If all lines are already present, it receives verified citation anchors and rewrites the complete answer with tools omitted. At most two citation recovery attempts are allowed, within the original tool and turn budgets. The grader keeps unread anchor locations out of the prompt.

## Live comparison

All four runs used the same pinned commits, model, 1024-token cap, and 4096-token context. The task determines the permitted file list. Within each task both conditions shared that list and the same recovery policy. No excerpts were preselected for the model. The Article task followed the individual article screen through loadArticle and GET articles/{slug?}.

| Task | Ranking | File reads | Outcome |
|---|---|---:|---|
| Books | [Older](website-citation-recovery-books-legacy-v2.jsonl) | 3 | Passed all checks after one tool-free citation repair. The frontend fetch was cited at useBookStore.js:13. |
| Books | [Intent-aware](website-citation-recovery-books-intent-v2.jsonl) | 2 | Reached the turn limit. It read the fetch but missed the UI call and Azure route declaration. |
| Article | [Older](website-citation-recovery-article-legacy-v2.jsonl) | 1 | Read the UI call. It answered before opening the API and the harness rejected the answer. |
| Article | [Intent-aware](website-citation-recovery-article-intent-v2.jsonl) | 3 | Read all three relevant files but missed the required lines in each and reached the turn limit. |

In the Books pass, the UI and route citations point to index.js:25 and BooksFunctions.cs:45. The structured context was sufficient to repair the missing fetch citation without another read. Earlier [older ranking](website-citation-recovery-legacy.jsonl) and [intent ranking](website-citation-recovery-intent.jsonl) runs used a first-pass repair message that highlighted only missing citations. Both failed. The final version requests the complete answer and supplies all already observed citation anchors on a repair.

The new ranking did not outperform the older one. The result also does not separate ranking from grouped-window presentation and the added intent parameter. Read-range traces show that relevant filenames alone did not establish evidence. Keep the newer ranking experimental. All 36 offline tests passed. The CLI defaults and both repository snapshots were unchanged.
